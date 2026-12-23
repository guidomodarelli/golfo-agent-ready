"""What the sync hook does at the start of a session, in one process: it reports, and leaves the work to the background.

Starting Python and loading the engine costs far more than any of these steps, and the session waits for them, so
they share a process. Nothing here uses the network nor writes in the repository: the update, the scripts of the
packs and the AI reviews run detached. A step that fails says why and the next ones still run, because the update
is what brings the fix.
"""

import os
import sys
import traceback
import types

import agent_ready_content as content_source
import agent_ready_pack_scripts as pack_scripts
from agent_ready_background import command_update_report
from agent_ready_common import sha256_of_text, skill_cache_directory
from agent_ready_detached import start_detached
from agent_ready_lockfile import read_lock
from agent_ready_manifest import configuration_of, print_ignored_configuration
from agent_ready_options import UPDATES_ENABLED_KEY, UPDATES_MODE_KEY, UPDATES_PINNED, UPDATES_REFRESH_KEY
from agent_ready_output import write_line
from agent_ready_review_refresh import command_refresh_reviews
from agent_ready_state_commands import automatic_sources, command_pack_scripts, command_status, report_engine_error
from agent_ready_state_contract import CONFLICTS_MOMENT_SESSION_START

LOG_PREFIX = "[marketplace-sync]"
LOG_KEY_LENGTH = 12


def attempt(step, *arguments):
    """The result of a step, or None when it failed, with the reason already printed."""
    try:
        return step(*arguments)
    except Exception as step_error:  # One broken step must not take the update of the session with it.
        if report_engine_error(step_error) is None:
            traceback.print_exc()
        return None
    finally:
        # Both streams reach the same log: each step keeps its place in it.
        sys.stdout.flush()
        sys.stderr.flush()


class SessionStart:
    """The steps for one project, with the options they share."""

    def __init__(self, arguments):
        self.project = arguments.project
        self.provider = arguments.provider
        self.hook = arguments.hook
        self.skill_dir = arguments.skill_dir

    def options(self, **options):
        """The arguments of an engine command, as its own command line would give them."""
        return types.SimpleNamespace(project=self.project, skill_dir=self.skill_dir, provider=self.provider, **options)

    def start(self, task, command, *arguments):
        """Run an engine command detached, with a log per task and project."""
        log = skill_cache_directory(f"{task}-{sha256_of_text(self.project)[:LOG_KEY_LENGTH]}.log")
        script = os.path.join(self.skill_dir, "scripts", "agent-ready-state.py")
        try:
            start_detached([sys.executable, script, command, "--project", self.project, *arguments], log)
        except OSError as start_error:
            write_line(f"WARNING: background task {task} could not start; it retries in the next session: {start_error}",
                       sys.stderr)

    def start_update(self):
        self.start("background-update", "background-update", "--skill-dir", self.skill_dir, "--hook", self.hook,
                   "--provider", self.provider)

    def use_content(self):
        """Switch to the content of this repository, from the cache only; False when it is not on this machine yet."""
        lock = read_lock(self.project)
        try:
            self.skill_dir, warning = content_source.content_skill_dir(
                configuration_of(self.project, True), self.skill_dir, (lock or {}).get("source"),
                offline=True, read_only=True)
        except content_source.ContentPendingError as pending_error:
            write_line(f"WARNING: {pending_error}", sys.stderr)
            return False
        if warning:
            write_line(f"WARNING: {warning}", sys.stderr)
        return True

    def pack_scripts(self):
        """The session-start scripts of the packs run whatever the update mode, as the last apply recorded them."""
        scripts = (read_lock(self.project) or {}).get("scripts", {})
        if any(entry.get("event") == pack_scripts.EVENT_SESSION_START for entry in scripts.values()):
            attempt(command_pack_scripts, self.options(previous_report=True))
            self.start("pack-scripts", "pack-scripts", "--skill-dir", self.skill_dir)

    def reviews(self):
        """Say how many AI reviews are out of date; the review itself never holds the session."""
        if command_refresh_reviews(self.options(announce=True)) == 0:
            self.start("refresh-reviews", "refresh-reviews", "--provider", self.provider)

    def status(self, **options):
        return command_status(self.options(**{"conflicts_only": None, "changed": None, "brief": False, "format": "text",
                                              "check": False, **options}))


def command_session_start(arguments):
    """Report what a session has to know and start the background work. Always 0: a session never fails for this."""
    session = SessionStart(arguments)

    def read_configuration():
        configuration = configuration_of(session.project)
        print_ignored_configuration(configuration, sys.stderr)
        return configuration, automatic_sources(configuration)

    # Every layer is validated before anything else: an unknown key or an invalid value could hide a pinned repository.
    configured = attempt(read_configuration)
    if configured is None:
        write_line("WARNING: the Agent Ready configuration is not valid; nothing was synchronized.", sys.stderr)
        return 0
    configuration, auto_sources = configured
    updates_enabled = configuration.value(UPDATES_ENABLED_KEY)
    # A pinned repository with a source in auto still syncs; its policy guards the rest.
    only_check = configuration.value(UPDATES_MODE_KEY) == UPDATES_PINNED and not auto_sources

    has_content = attempt(session.use_content)
    if has_content is None:
        write_line("WARNING: could not prepare the golfo content; nothing was synchronized.", sys.stderr)
        return 0
    if not has_content:
        # Nothing is reported from other content: the update downloads the one of this repository.
        if updates_enabled:
            write_line(f"{LOG_PREFIX} The golfo content of this repository is not on this machine yet; the sync downloads "
                       "it in the background.")
            session.start_update()
        else:
            write_line(f"{LOG_PREFIX} The golfo content of this repository is not on this machine yet and automatic "
                       f"updates are off ({UPDATES_ENABLED_KEY}: false); an apply downloads it.")
        return 0

    attempt(session.pack_scripts)
    if not only_check or not updates_enabled:
        # The status of a pinned repository, below, lists the conflicts already.
        attempt(lambda: session.status(conflicts_only=CONFLICTS_MOMENT_SESSION_START))
    attempt(session.reviews)
    if not updates_enabled:
        write_line(f"{LOG_PREFIX} Automatic updates are off ({UPDATES_ENABLED_KEY}: false); nothing was checked or synchronized.")
        return 0
    attempt(command_update_report, session.options())
    if only_check:
        write_line(f"{LOG_PREFIX} Repository pinned ({UPDATES_MODE_KEY}: {UPDATES_PINNED}); checking without writing.")
        attempt(lambda: session.status(brief=True))
    # A pinned repository with refresh off has nothing to do in the background.
    if not only_check or configuration.value(UPDATES_REFRESH_KEY):
        session.start_update()
    return 0
