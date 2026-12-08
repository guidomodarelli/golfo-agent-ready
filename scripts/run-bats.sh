#!/usr/bin/env bash
# Run the bats of this repository (the devDependency pinned in package.json) with the options and test
# files it gets:
#
#   bash scripts/run-bats.sh [--workers <number>|auto] [--shard <index>/<count>] [bats options] <test files...>
#
# --workers  Split the tests among that many bats running at once (auto: one per CPU). Each line of their
#            output starts with the number of its worker, and the failures are printed again at the end.
# --shard    Run only one part of the tests, to split them among the jobs of the CI: 2/3 is the second of three.
#
# Both deal the tests one by one, in order, so no list of suites has to be balanced by hand. The run fails
# when the tests that ran are not exactly the ones dealt. This is not `bats --jobs`, which needs GNU parallel
# and flock (Git Bash has neither) and shares BATS_FILE_TMPDIR among tests that run at the same time.
#
# Every bats run of the repository goes through here, so that bats starts from a path without a drive
# letter. On Windows the pnpm shim (`pnpm exec bats`, or `bats` in a package.json script) starts bats by
# its C:\ path, and bats loads its library from there. The DEBUG trap that bats keeps for the whole run
# turns every C:/ source path it sees into a /c/ one in a subshell, so in Git Bash each command of the
# library costs a process: about three minutes per run of bootstrap.bats before its first test, and a few
# seconds per test (#95). Started by its /c/ path, bats never takes that branch. On Linux and macOS both
# ways start the same bats from the same path.
#
# Exit codes: the ones of bats, or 1 when bats is not installed, an option is not valid or a test did not run.
set -euo pipefail

repository_root="$(CDPATH='' cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
bats_executable="$repository_root/node_modules/bats/bin/bats"

fail() {
  printf 'run-bats: %s\n' "$1" >&2
  exit 1
}

[[ -f "$bats_executable" ]] \
  || fail "bats is not installed in $repository_root/node_modules; run pnpm install in $repository_root first."

workers=1
shard_index=1
shard_count=1
split=0
filtered=0
bats_arguments=()
test_files=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --workers | --shard)
      [[ $# -gt 1 ]] || fail "$1 needs a value."
      split=1
      if [[ "$1" == --workers ]]; then
        workers="$2"
      else
        [[ "$2" =~ ^([1-9][0-9]*)/([1-9][0-9]*)$ ]] || fail "--shard takes <index>/<count>, such as 2/3, not '$2'."
        shard_index="${BASH_REMATCH[1]}"
        shard_count="${BASH_REMATCH[2]}"
        [[ "$shard_index" -le "$shard_count" ]] || fail "--shard $2 asks for a part that does not exist."
      fi
      shift
      ;;
    *.bats) test_files+=("$1") ;;
    -f | --filter* | --negative-filter | -j | --jobs | -c | --count) filtered=1; bats_arguments+=("$1") ;;
    *) bats_arguments+=("$1") ;;
  esac
  shift
done

if [[ "$split" -eq 0 ]]; then
  # The + forms: Bash 3.2 (macOS) takes an empty array for an unset variable.
  exec bash "$bats_executable" ${bats_arguments[@]+"${bats_arguments[@]}"} ${test_files[@]+"${test_files[@]}"}
fi

if [[ "$workers" == auto ]]; then
  workers="$(nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || printf '%s' "${NUMBER_OF_PROCESSORS:-1}")"
fi
[[ "$workers" =~ ^[1-9][0-9]*$ ]] || fail "--workers takes a number or auto, not '$workers'."
[[ "$filtered" -eq 0 ]] || fail "--workers and --shard choose the tests by name: they do not go with a filter, --jobs or --count."
[[ "${#test_files[@]}" -gt 0 ]] || fail "--workers and --shard need the test files (*.bats)."

run_directory="$(mktemp -d)"
worker_processes=()
stop_workers() {
  trap - EXIT INT TERM HUP
  local process
  for process in ${worker_processes[@]+"${worker_processes[@]}"}; do
    kill "$process" 2>/dev/null || true
  done
  rm -rf "$run_directory"
}
trap stop_workers EXIT
trap 'stop_workers; exit 130' INT
trap 'stop_workers; exit 143' TERM HUP

# The names have to be found, and be unique, for a filter by name to run each test once.
sed -n 's/^@test "\(.*\)" {$/\1/p' "${test_files[@]}" > "$run_directory/names"
declared="$(cat "${test_files[@]}" | grep -cE '^[[:space:]]*@test[[:space:]]' || true)"
found="$(wc -l < "$run_directory/names" | tr -d ' ')"
[[ "$found" -eq "$declared" ]] || fail "$declared tests are declared and only $found as: @test \"name\" {"
repeated="$(LC_ALL=C sort "$run_directory/names" | uniq -d)"
[[ -z "$repeated" ]] || fail "these test names are repeated; make them unique: $repeated"

awk -v index_in_count="$shard_index" -v count="$shard_count" '(NR - 1) % count == index_in_count - 1' \
  "$run_directory/names" > "$run_directory/dealt"
dealt="$(wc -l < "$run_directory/dealt" | tr -d ' ')"
[[ "$dealt" -gt 0 ]] || fail "no test is left for --shard $shard_index/$shard_count."
[[ "$workers" -le "$dealt" ]] || workers="$dealt"
printf 'run-bats: %s of %s tests (shard %s/%s) with %s workers.\n' "$dealt" "$found" "$shard_index" "$shard_count" "$workers"

# run_worker <number>: its tests, with its number before each line and its whole output in <number>.log.
run_worker() {
  local pattern bats_process
  pattern="$(awk -v worker="$1" -v count="$workers" '(NR - 1) % count == worker - 1' "$run_directory/dealt" \
    | sed -e 's/[][\.*^$+?(){}|]/\\&/g' -e 's/.*/^&$/' | paste -sd '|' -)"
  mkfifo "$run_directory/$1.pipe"
  awk -v worker="$1" -v log_file="$run_directory/$1.log" \
    '{ print > log_file; print "[" worker "] " $0; fflush() }' < "$run_directory/$1.pipe" &
  bash "$bats_executable" --formatter tap ${bats_arguments[@]+"${bats_arguments[@]}"} --filter "$pattern" \
    "${test_files[@]}" > "$run_directory/$1.pipe" 2>&1 &
  bats_process=$!
  trap 'kill "$bats_process" 2>/dev/null; exit 143' TERM
  local status=0
  wait "$bats_process" || status=$?
  wait
  return "$status"
}

for ((worker = 1; worker <= workers; worker++)); do
  run_worker "$worker" &
  worker_processes+=("$!")
done
exit_status=0
for process in "${worker_processes[@]}"; do
  wait "$process" || exit_status=$?
done
worker_processes=()

# The result lines of TAP: "ok 3 name" and "not ok 3 name".
cat "$run_directory"/*.log > "$run_directory/all"
ran="$(grep -cE '^(not )?ok [0-9]+ ' "$run_directory/all" || true)"
failed="$(grep -cE '^not ok [0-9]+ ' "$run_directory/all" || true)"
if [[ "$failed" -gt 0 ]]; then
  printf '\nrun-bats: the tests that failed:\n'
  awk '/^((not )?ok [0-9]+ |1\.\.)/{ shown = /^not / } shown' "$run_directory/all"
fi
printf '\nrun-bats: %s tests ran, %s failed.\n' "$ran" "$failed"
[[ "$ran" -eq "$dealt" ]] || fail "$dealt tests had to run and $ran did."
exit "$exit_status"
