"""Start a command in the background, detached from the session that asked for it."""

import importlib.util
import os
import pathlib

RUN_DETACHED_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run-detached.py")


def start_detached(command, log_path):
    """Run ``command`` with the detached runner of the skill: a session of its own and a private log."""
    specification = importlib.util.spec_from_file_location("run_detached", RUN_DETACHED_PATH)
    run_detached = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(run_detached)
    run_detached.run_detached(command, pathlib.Path(log_path))
