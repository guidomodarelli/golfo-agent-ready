"""How the entry points of the engine start: the Python they need and where it keeps the compiled modules.

Every apply and session hook starts Python many times, and compiling the modules of the engine is more than half
of a start. They are compiled once per installation, in the per-user cache: the directory of the engine may be a
read-only snapshot, and a __pycache__ there would change what an update compares.

An entry point imports this module with sys.dont_write_bytecode set, so that not even this one leaves bytecode
beside it, and calls start() before it imports the rest of the engine. This module is the only one that an older
Python reads, so it keeps to a syntax that one understands.
"""

import hashlib
import os
import shutil
import sys

# The one place that says it: the lockfile, doctor and the message of an older Python take it from here.
MINIMUM_PYTHON = (3, 13)
MINIMUM_PYTHON_TEXT = ".".join(str(part) for part in MINIMUM_PYTHON)
# bootstrap.sh tells it from a configuration that is not valid.
UNSUPPORTED_PYTHON_STATUS = 9

BYTECODE_DIRECTORY_NAME = "bytecode"
# The engine directory whose modules an entry of the cache has: the entry goes when the directory is gone.
SOURCE_FILE_NAME = "source"
KEY_LENGTH = 16


def require_supported_python():
    """Stop, saying what to install, when this Python is older than the engine needs."""
    if sys.version_info[:2] >= MINIMUM_PYTHON:
        return
    running = ".".join(str(part) for part in sys.version_info[:3])
    sys.stderr.write("ERROR: Agent Ready needs Python {0} or newer, and python3 is {1} ({2}). Install it from "
                     "https://www.python.org/downloads/ and put it first on PATH as python3.\n".format(
                         MINIMUM_PYTHON_TEXT, running, sys.executable))
    sys.exit(UNSUPPORTED_PYTHON_STATUS)


def bytecode_root():
    """The same per-user cache as agent_ready_common.skill_cache_directory, without importing it uncompiled."""
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.environ.get("HOME") or os.path.expanduser("~"), ".cache")
    return os.path.join(os.path.abspath(base), "agent-ready-setup", BYTECODE_DIRECTORY_NAME)


def remove_orphans(root):
    """Remove the bytecode of the installations that are no longer on this machine."""
    for name in os.listdir(root):
        entry = os.path.join(root, name)
        try:
            with open(os.path.join(entry, SOURCE_FILE_NAME), encoding="utf-8") as source_file:
                source = source_file.read()
        except (OSError, ValueError):
            continue  # Another process is creating it, or it is not an entry of this cache.
        if not os.path.isdir(source):
            shutil.rmtree(entry, ignore_errors=True)


def keep_bytecode_in_cache():
    """Compile the modules imported from now on into the per-user cache.

    Python's own switches win: -B and PYTHONDONTWRITEBYTECODE write nothing, and PYTHONPYCACHEPREFIX keeps its
    directory. Without a cache to write in, every start compiles the engine again and nothing else changes.
    """
    if sys.flags.dont_write_bytecode:
        return
    if sys.pycache_prefix is None:
        engine_directory = os.path.dirname(os.path.abspath(__file__))
        try:
            root = bytecode_root()
            key = hashlib.sha256(os.fsencode(engine_directory)).hexdigest()[:KEY_LENGTH]
            entry = os.path.join(root, key)
            if not os.path.isfile(os.path.join(entry, SOURCE_FILE_NAME)):
                os.makedirs(entry, mode=0o700, exist_ok=True)
                with open(os.path.join(entry, SOURCE_FILE_NAME), "w", encoding="utf-8") as source_file:
                    source_file.write(engine_directory)
                remove_orphans(root)
        except (OSError, ValueError):
            return
        sys.pycache_prefix = entry
    sys.dont_write_bytecode = False


def start():
    """What every entry point does before it imports the engine."""
    require_supported_python()
    keep_bytecode_in_cache()
