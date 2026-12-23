"""The commit of a background update (updates.commit): only what the update wrote, and nothing else.

The update runs detached while people and agents work in the same checkout, so a changed file is not proof
of who changed it. A file goes in the commit only when its content proves it is the update's:

- a managed asset, whose hash is the one of the lockfile, and its .claude view;
- the lockfile;
- a file shared with the project (AGENTS.md, .gitignore...), when nothing outside the managed blocks
  differs from HEAD, and the CLAUDE.md proxy next to a nested AGENTS.md.

When one of them cannot be proven, nothing is committed: a lockfile committed without its assets would
leave the repository out of date for the CI check. The merged JSON files (.claude/settings.json,
.codex/hooks.json) mix entries of the project and of the engine with no mark between them, so they stay in
the working tree and the report names them.
"""

import os
import signal
import subprocess
import tempfile

import agent_ready_blocks as managed_blocks
import agent_ready_learning as learning
import agent_ready_nested as nested
import agent_ready_pack_scripts as pack_scripts
from agent_ready_common import LOCAL_ABSENT, local_state, sha256_of_file
from agent_ready_layout import MANAGED_BLOCK_END, MANAGED_BLOCK_START
from agent_ready_lockfile import LOCK_RELATIVE_PATH, STATE_APPLIED
from agent_ready_sync import git, git_environment, git_path, in_progress

SHARED_DIRECTORY = ".agents/"
CLAUDE_DIRECTORY = ".claude/"
# Where the engine also writes files this module cannot prove: the report names the ones left there.
ENGINE_PATHS = (SHARED_DIRECTORY, CLAUDE_DIRECTORY, ".codex/", ".mcp.json")
COMMIT_SUBJECT = "chore(agent-ready): update {sources}"
COMMIT_SUBJECT_WITHOUT_SOURCES = "chore(agent-ready): update managed files"
# The hooks of the project run in the commit: past this, one is taken as hung.
COMMIT_TIMEOUT_SECONDS = 300
REGULAR_FILE_MODES = {"100644", "100755"}
COMMIT_BODY_KEYS = ("created", "updated", "restored", "retired")


class CommitHeldError(Exception):
    """The update stays in the working tree; the message says why, for the next session."""


class CommitTimeoutError(CommitHeldError):
    """A Git command that runs code of the project did not finish, and was stopped."""


def run_git(project_root, *arguments):
    """A Git command that must work: its error is the reason the commit waits."""
    completed = git(project_root, "--literal-pathspecs", *arguments)
    if completed.returncode != 0:
        raise CommitHeldError(f"git {arguments[0]} failed: {(completed.stderr or completed.stdout).strip()}")
    return completed.stdout


def run_git_with_hooks(project_root, *arguments):
    """run_git for a command that runs hooks or filters of the project: a hung one must not keep the locks."""
    # A file and not a pipe: what a hook leaves running would hold the pipe open.
    with tempfile.TemporaryFile() as output:
        process, job = pack_scripts.start_process_tree(
            ["git", "-C", project_root, "--literal-pathspecs", *arguments],
            env=git_environment(), stdout=output, stderr=subprocess.STDOUT)
        try:
            return_code = process.wait(timeout=COMMIT_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            pack_scripts.stop_process_tree(process, job)
            timeout = CommitTimeoutError(f"git {arguments[0]} did not finish in {COMMIT_TIMEOUT_SECONDS} seconds and was stopped")
            # Git removes its locks when SIGTERM ends it, and only then.
            timeout.left_locks = os.name == "nt" or process.poll() != -signal.SIGTERM
            raise timeout from None
        finally:
            if job:
                job.close()
        if return_code != 0:
            output.seek(0)
            raise CommitHeldError(f"git {arguments[0]} failed: {output.read().decode('utf-8', 'replace').strip()}")


def mode_changes(project_root):
    """{path: whether its content is the one of HEAD} of the files whose executable bit differs from HEAD."""
    options = ("HEAD", "--relative", "--no-renames", "--no-ext-diff", "-z")
    records = run_git(project_root, "diff", "--raw", *options).split("\0")
    changed = [path for modes, path in zip(records[::2], records[1::2])
               if len({modes[1:7], modes[8:14]} & REGULAR_FILE_MODES) == 2]
    if not changed:
        return {}
    same_content = {record[len("0\t0\t"):] for record in run_git(project_root, "diff", "--numstat", *options).split("\0")
                    if record.startswith("0\t0\t")}
    return {path: path in same_content for path in changed}


def changed_paths(project_root):
    """Project paths that differ from HEAD, staged or not, untracked files included."""
    prefix = run_git(project_root, "rev-parse", "--show-prefix").rstrip("\n")
    records = run_git(project_root, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all").split("\0")
    return {record[3:][len(prefix):] for record in records if record and record[3:].startswith(prefix)}


def current_branch(project_root):
    """The full name of the checked out branch, or None on a detached HEAD."""
    return git(project_root, "symbolic-ref", "--quiet", "HEAD").stdout.strip() or None


def state_before_update(project_root):
    """What the commit needs to know from before the update: the branch, and whether one already waits."""
    try:
        return {"branch": current_branch(project_root), "pending": LOCK_RELATIVE_PATH in changed_paths(project_root)}
    except CommitHeldError as git_error:
        return {"error": str(git_error)}


def without_edge_blanks(lines):
    """The lines without the blank ones at the start and the end, which the writer of the blocks adds and removes."""
    filled = [index for index, line in enumerate(lines) if line.strip()]
    return lines[filled[0]:filled[-1] + 1] if filled else []


def split_managed(text, destination):
    """(lines of the project, lines of the managed blocks) of a shared file.

    Blank lines count as any other: only the ones that separate a block from the project's text are
    normalized, to one."""
    lines = text.replace("\r\n", "\n").split("\n")
    spans = list(managed_blocks.parse(text, destination).values())
    if MANAGED_BLOCK_START in lines and MANAGED_BLOCK_END in lines:
        spans.append((lines.index(MANAGED_BLOCK_START), lines.index(MANAGED_BLOCK_END)))
    project, managed, position = [], [], 0
    for start, end in [*sorted(spans), (len(lines), len(lines))]:
        segment = without_edge_blanks(lines[position:start])
        if segment:
            project += ([""] if project else []) + segment
        managed += lines[start:end + 1]
        position = end + 1
    return project, managed


def shared_file_change(project_root, destination):
    """(the project's part differs from HEAD, the managed part differs) of a shared file; both when unreadable."""
    path = os.path.join(project_root, destination)
    if os.path.islink(path) or (os.path.lexists(path) and not os.path.isfile(path)):
        return True, True
    committed = git(project_root, "show", f"HEAD:./{destination}")
    try:
        before = split_managed(committed.stdout if committed.returncode == 0 else "", destination)
        after = split_managed(managed_blocks.read_text(path) if os.path.exists(path) else "", destination)
    except (managed_blocks.MarkerError, UnicodeDecodeError):
        return True, True
    return before[0] != after[0], before[1] != after[1]


def has_written_blocks(project_root, destination, after):
    """True when every block the lockfile records for a shared file holds what the update applied."""
    return all(entry.get("state") == STATE_APPLIED
               and managed_blocks.local_sha256(project_root, destination, block_id) == entry["sha256"]
               for block_id, entry in ((after.get("blocks") or {}).get(destination) or {}).items())


def staged_apart(project_root, paths):
    """The paths whose staged content is neither HEAD's nor the working tree's: a commit would lose it."""
    staged, unstaged = (
        set(run_git(project_root, "diff", *option, "--name-only", "--relative", "--no-renames", "-z", "--", *paths).split("\0"))
        for option in (["--cached"], []))
    return sorted((staged & unstaged) - {""})


def is_written_asset(project_root, destination, assets_after):
    """True when a managed asset is exactly what the lockfile says: its content, or gone when retired."""
    state = local_state(os.path.join(project_root, destination))
    entry = assets_after.get(destination)
    return state == (entry["sha256"] if entry else LOCAL_ABSENT)


def is_view_of(project_root, view, asset):
    """True when a .claude path shows its .agents asset, or is gone."""
    view_path, asset_path = os.path.join(project_root, view), os.path.join(project_root, asset)
    if not os.path.lexists(view_path):
        return True
    if not os.path.isfile(view_path) or not os.path.isfile(asset_path):
        return False
    return os.path.samefile(view_path, asset_path) or sha256_of_file(view_path) == sha256_of_file(asset_path)


def paths_of_update(project_root, before, after, changed):
    """The changed paths the update wrote; CommitHeldError when one also holds someone else's change."""
    assets_after = {destination: entry for destination, entry in after.get("assets", {}).items()
                    if entry.get("state") == STATE_APPLIED}
    # An asset kept as a conflict is the project's file: it is not in either group.
    retired = set(before.get("assets", {})) - set(after.get("assets", {}))
    retired = {destination for destination in retired if not os.path.lexists(os.path.join(project_root, destination))}
    managed = set(assets_after) | retired
    shared = {*(before.get("blocks") or {}), *(after.get("blocks") or {}), managed_blocks.INSTRUCTION_SECTIONS_DESTINATION}
    proxies = {nested.proxy_of(destination) for destination in shared if nested.is_nested_destination(destination)}

    modes = mode_changes(project_root)
    selected, unproven = [], []
    for path in sorted(changed):
        if modes.get(path):
            # Only its permissions changed: the update writes a file when its content differs.
            continue
        if path == LOCK_RELATIVE_PATH:
            proven = path not in modes
        elif path in managed:
            proven = is_written_asset(project_root, path, assets_after)
        elif path.startswith(CLAUDE_DIRECTORY) and SHARED_DIRECTORY + path[len(CLAUDE_DIRECTORY):] in managed:
            proven = is_view_of(project_root, path, SHARED_DIRECTORY + path[len(CLAUDE_DIRECTORY):])
        elif path in shared:
            project_changed, managed_changed = shared_file_change(project_root, path)
            if not managed_changed:
                # Only the project edited it: the update does not need it.
                continue
            # The update keeps the permissions of a shared file.
            proven = not project_changed and path not in modes and has_written_blocks(project_root, path, after)
        elif path in proxies:
            absolute_path = os.path.join(project_root, path)
            proven = not os.path.lexists(absolute_path) or nested.is_proxy(absolute_path, nested.NESTED_PROXY_TEXT)
        else:
            continue
        (selected if proven else unproven).append(path)
    if unproven:
        raise CommitHeldError(f"{', '.join(unproven)} also has changes that are not of the update")
    return selected


def commit_message(changes):
    """Which versions the update moved to in the subject, and what it did to each file in the body."""
    sources = ", ".join(changes.get("sources", []))
    subject = COMMIT_SUBJECT.format(sources=sources) if sources else COMMIT_SUBJECT_WITHOUT_SOURCES
    details = [f"{key}: {destination}" for key in COMMIT_BODY_KEYS for destination in changes.get(key, [])]
    return "\n".join([subject, "", *details]).rstrip("\n") + "\n"


def commit_paths(project_root, paths, message):
    """Commit only ``paths``, whatever else is staged; a rejected commit leaves none of them staged."""
    head = run_git(project_root, "rev-parse", "HEAD").strip()
    try:
        run_git_with_hooks(project_root, "add", "-A", "--", *paths)
        run_git_with_hooks(project_root, "commit", "--quiet", "-m", message, "--", *paths)
    except CommitHeldError as held:
        timed_out = isinstance(held, CommitTimeoutError)
        # A post-commit hook that hangs does so with the commit already made.
        if not timed_out or git(project_root, "rev-parse", "--verify", "--quiet", "HEAD^").stdout.strip() != head:
            index_lock = git_path(project_root, "index.lock")
            if timed_out and held.left_locks and os.path.exists(index_lock):
                os.unlink(index_lock)
            git(project_root, "--literal-pathspecs", "reset", "--quiet", "--", *paths)
            raise
    return run_git(project_root, "rev-parse", "--short", "HEAD").strip()


def commit_update(project_root, state_before, before, after, changes):
    """Commit what the update wrote. Returns {"commit", "left"}, {"held"} with the reason, or {}."""
    try:
        if state_before.get("error"):
            raise CommitHeldError(state_before["error"])
        changed = changed_paths(project_root)
        if state_before["pending"]:
            if before == after:
                # This run adds nothing to the update that waits: the session already heard about it.
                return {}
            # Someone is reviewing it: a commit now would take their update along with this one.
            raise CommitHeldError(f"{LOCK_RELATIVE_PATH} already had changes without a commit")
        # The learning commits too: one writer at a time.
        with learning.RegistryLock(project_root):
            paths = paths_of_update(project_root, before, after, changed)
            if not paths:
                return {}
            branch = current_branch(project_root)
            if branch is None or branch != state_before["branch"]:
                raise CommitHeldError("the checkout is not on the branch the update started on")
            staged = staged_apart(project_root, paths)
            if staged:
                raise CommitHeldError(f"{', '.join(staged)} has staged changes that the working tree does not have")
            if in_progress(project_root):
                raise CommitHeldError("a merge, rebase, cherry-pick or revert is in progress")
            commit = commit_paths(project_root, paths, commit_message(changes))
        left = sorted(path for path in changed - set(paths) if path.startswith(ENGINE_PATHS))
        return {"commit": commit, "left": left}
    except (CommitHeldError, learning.RegistryLockedError, OSError, subprocess.SubprocessError) as held:
        return {"held": str(held)}
