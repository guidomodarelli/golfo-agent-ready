#!/usr/bin/env bats

setup() {
  repository_root="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
  test_root="$(mktemp -d)"
  skill="plugins/golfo-agent-ready/skills/agent-ready-setup"
  mkdir -p "$test_root/repo/scripts"
  cp "$repository_root/scripts/select-test-jobs.js" "$test_root/repo/scripts/"
  cd "$test_root/repo"
  git -c init.defaultBranch=main init -q
  git config user.name "Select Jobs Test"
  git config user.email "select-jobs-test@example.invalid"
  change "$skill/scripts/engine.py"
  git add -A
  git commit -qm "Base"
  git switch -qc feature/change
}

teardown() {
  cd "$repository_root"
  rm -rf "$test_root"
}

change() {
  local changed_file
  for changed_file in "$@"; do
    mkdir -p "$(dirname "$changed_file")"
    printf 'change\n' >> "$changed_file"
  done
}

# The jobs selected for the changes since main, in one line.
selected_jobs() {
  node scripts/select-test-jobs.js "${1:-main}" 2>/dev/null | sed -n 's/=true$//p' | paste -sd ' ' -
}

@test "documentation and evals select no job" {
  change README.md docs/testing.md "$skill/references/sync.md" "$skill/evals/eval-config.json"
  git add -A
  git commit -qm "Docs"
  [ "$(selected_jobs)" = "" ]
}

@test "a document that a test reads or the engine installs still selects its tests" {
  change "$skill/references/configuration-keys.md"
  [ "$(selected_jobs)" = "agent-ready" ]
  rm "$skill/references/configuration-keys.md"
  change "$skill/assets/claude-proxy.md"
  [ "$(selected_jobs)" = "shell agent-ready browser" ]
}

@test "a SKILL.md nested in the evals selects the validation of the plugins" {
  change "$skill/evals/fixtures/SKILL.md"
  [ "$(selected_jobs)" = "shell" ]
}

@test "the engine, the CI and a file without a rule select every job, even beside documentation" {
  for changed_file in "$skill/scripts/engine.py" .github/workflows/tests.yml scripts/select-test-jobs.js new-tool.toml; do
    change README.md "$changed_file"
    [ "$(selected_jobs)" = "shell agent-ready browser" ]
    git stash -qu
  done
}

@test "jobs of different files add up" {
  change packages/agent-ready/bin/agent-ready.js
  [ "$(selected_jobs)" = "shell" ]
  change "$skill/tests/bootstrap.bats"
  [ "$(selected_jobs)" = "shell agent-ready" ]
}

@test "an engine file moved to the documentation counts as an engine change" {
  mkdir docs
  git mv "$skill/scripts/engine.py" docs/engine.md
  git commit -qm "Move"
  [ "$(selected_jobs)" = "shell agent-ready browser" ]
}

@test "what main changed after the branch started does not count" {
  change README.md
  git add -A
  git commit -qm "Docs"
  git switch -q main
  change "$skill/scripts/engine.py"
  git commit -qam "Engine"
  git switch -q feature/change
  [ "$(selected_jobs)" = "" ]
}

@test "a base that does not exist selects every job" {
  [ "$(selected_jobs missing-branch)" = "shell agent-ready browser" ]
}
