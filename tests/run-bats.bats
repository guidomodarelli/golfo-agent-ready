#!/usr/bin/env bats

setup() {
  repository_root="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
  launcher="$repository_root/scripts/run-bats.sh"
  test_root="$(mktemp -d)"
  test_root="$(cd "$test_root" && pwd -P)"
  # A suite with one tagged test that records the root bats ran from, and one that always fails.
  cat > "$test_root/sample.bats" <<'EOF'
# bats test_tags=area:sample
@test "records the root of bats" {
  printf '%s\n' "$BATS_ROOT" > "$BATS_TEST_DIRNAME/bats-root"
}

@test "fails on purpose" {
  false
}
EOF
}

# The bats under test runs without the timeout of the bats running this file: in Git Bash the watchdog of
# that timeout outlives its test, and `run` waits for it to close the output.
run_launcher() {
  run env -u BATS_TEST_TIMEOUT bash "$@"
}

teardown() {
  cd "$repository_root"
  rm -rf "$test_root"
}

@test "runs the bats pinned in package.json" {
  pinned_version="$(node -p 'require(process.argv[1]).devDependencies.bats' "$repository_root/package.json")"

  run_launcher "$launcher" --version

  [ "$status" -eq 0 ]
  [ "$output" = "Bats $pinned_version" ]
}

@test "passes its options and files to bats and returns its exit status" {
  run_launcher "$launcher" --filter-tags area:sample "$test_root/sample.bats"

  [ "$status" -eq 0 ]
  [[ "$output" == *"ok 1 records the root of bats"* ]]
  [[ "$output" != *"fails on purpose"* ]]

  run_launcher "$launcher" "$test_root/sample.bats"

  [ "$status" -eq 1 ]
  [[ "$output" == *"not ok 2 fails on purpose"* ]]
}

@test "starts bats from a path without a drive letter" {
  run_launcher "$launcher" --filter-tags area:sample "$test_root/sample.bats"

  [ "$status" -eq 0 ]
  bats_root="$(cat "$test_root/bats-root")"
  [[ "$bats_root" == */node_modules/* ]]
  [[ ! "$bats_root" =~ ^[A-Za-z]: ]]
}

@test "starts bats from a path without a drive letter when it is called by its Windows path" {
  command -v cygpath >/dev/null || skip "only Windows paths carry a drive letter"

  # The way the Windows CI calls it: by $GITHUB_WORKSPACE, a D:\ path.
  run_launcher "$(cygpath -w "$launcher")" --filter-tags area:sample "$test_root/sample.bats"

  [ "$status" -eq 0 ]
  bats_root="$(cat "$test_root/bats-root")"
  [[ ! "$bats_root" =~ ^[A-Za-z]: ]]
}

@test "says to run pnpm install when bats is not installed" {
  mkdir -p "$test_root/repository/scripts"
  cp "$launcher" "$test_root/repository/scripts/run-bats.sh"

  run_launcher "$test_root/repository/scripts/run-bats.sh" --version

  [ "$status" -eq 1 ]
  [[ "$output" == "run-bats: bats is not installed in $test_root/repository/node_modules;"* ]]
  [[ "$output" == *"run pnpm install"* ]]
}

# Two suites of seven tests; each test leaves its name in ran.log.
write_numbered_suites() {
  local suite number
  for suite in first second; do
    for number in 1 2 3 4 5 6 7; do
      printf '@test "%s (%s) costs 1.00 [a|b]? ñ" {\n  echo "%s %s" >> "$BATS_TEST_DIRNAME/ran.log"\n}\n' \
        "$suite" "$number" "$suite" "$number"
    done > "$test_root/$suite.bats"
  done
}

@test "the workers of every shard run each test exactly once" {
  write_numbered_suites
  for shard in 1/3 2/3 3/3; do
    run_launcher "$launcher" --workers 2 --shard "$shard" "$test_root/first.bats" "$test_root/second.bats"
    [ "$status" -eq 0 ]
    [[ "$output" == *" of 14 tests (shard $shard) with 2 workers."* ]]
    [[ "$output" == *" tests ran, 0 failed."* ]]
  done
  [ "$(wc -l < "$test_root/ran.log")" -eq 14 ]
  [ "$(sort -u "$test_root/ran.log" | wc -l)" -eq 14 ]
}

@test "a failure in one worker fails the run and is printed again at the end" {
  write_numbered_suites
  printf '@test "breaks" {\n  echo "the reason"\n  false\n}\n' > "$test_root/broken.bats"
  run_launcher "$launcher" --workers 3 "$test_root/first.bats" "$test_root/broken.bats"
  [ "$status" -eq 1 ]
  [[ "${output##*the tests that failed:}" == *"not ok"*"breaks"*"the reason"* ]]
  [[ "${output##*the tests that failed:}" != *"costs"* ]]
  [[ "$output" == *"8 tests ran, 1 failed."* ]]
}

@test "a run where a test is lost fails although no test failed" {
  write_numbered_suites
  # A bats that ends well after its first test.
  mkdir -p "$test_root/repository/scripts" "$test_root/repository/node_modules/bats/bin"
  cp "$launcher" "$test_root/repository/scripts/run-bats.sh"
  printf 'printf "1..1\\nok 1 the first one\\n"\n' > "$test_root/repository/node_modules/bats/bin/bats"

  run_launcher "$test_root/repository/scripts/run-bats.sh" --workers 2 "$test_root/first.bats"

  [ "$status" -eq 1 ]
  [[ "$output" == *"2 tests ran, 0 failed."* ]]
  [[ "$output" == *"run-bats: 7 tests had to run and 2 did."* ]]
}

@test "tests that a filter by name could lose or repeat stop the run before it starts" {
  write_numbered_suites
  cp "$test_root/first.bats" "$test_root/copy.bats"
  run_launcher "$launcher" --workers 2 "$test_root/first.bats" "$test_root/copy.bats"
  [ "$status" -eq 1 ]
  [[ "$output" == *"these test names are repeated"* ]]

  printf "@test 'single quotes' {\n  true\n}\n" > "$test_root/quotes.bats"
  run_launcher "$launcher" --workers 2 "$test_root/first.bats" "$test_root/quotes.bats"
  [ "$status" -eq 1 ]
  [[ "$output" == *"8 tests are declared and only 7"* ]]
  [ ! -e "$test_root/ran.log" ]
}

@test "a shard or a number of workers that is not valid says what it takes" {
  for arguments in "--shard 4/3" "--shard 0/3" "--shard 2" "--workers none" "--workers 2 --filter x" "--workers"; do
    run_launcher "$launcher" $arguments "$test_root/sample.bats"
    [ "$status" -eq 1 ]
    [[ "$output" == "run-bats: --"* ]]
  done
}
