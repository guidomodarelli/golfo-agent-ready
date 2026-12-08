# A PATH without the agent CLIs of this machine, for the tests that simulate one where some are missing. Source
# it from a test with `source "$BATS_TEST_DIRNAME/provider-free-path.bash"`; it needs $test_root.

# Print the given folders as a PATH. A folder that has an agent CLI (a distribution package leaves it in
# /usr/bin, beside Bash and Git) is replaced by a mirror of links without it; the others stay as they are.
provider_free_path() {
  local folder provider mirror joined=""
  mkdir -p "$test_root/provider-free"
  for folder in "$@"; do
    for provider in claude codex agy; do
      [ -e "$folder/$provider" ] || continue
      mirror="$(mktemp -d "$test_root/provider-free/XXXXXX")"
      ln -s "$folder"/* "$mirror/"
      rm -f "$mirror/claude" "$mirror/codex" "$mirror/agy"
      folder="$mirror"
      break
    done
    joined="${joined:+$joined:}$folder"
  done
  printf '%s\n' "$joined"
}
