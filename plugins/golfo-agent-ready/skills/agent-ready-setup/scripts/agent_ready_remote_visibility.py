"""Who can read the remote of the team sync: the check that keeps an office out of a public repository.

What an office learns and its documents can name its clients, so the sync pushes only to a repository that
an anonymous visitor cannot read (``sync.visibility``). The check does what that visitor would do: it lists
the repository over HTTPS with no credentials. It needs no API or CLI of a host, so it answers the same for
GitHub, GitLab, Bitbucket or a server of the office.
"""

import os
import re
import subprocess
import tempfile
from urllib.parse import urlsplit, urlunsplit

VISIBILITY_KEY = "sync.visibility"
REQUIRE_PRIVATE = "private"
ALLOW_ANY = "any"

PRIVATE = "private"
PUBLIC = "public"
UNKNOWN = "unknown"

CHECK_TIMEOUT_SECONDS = 20
# What Git says when the server has something there and asks a visitor for an account.
ACCOUNT_HINTS = ("could not read username", "could not read password", "authentication failed", "returned error: 401")
# What Git says when the server shows a visitor nothing there. It proves the repository is private only when the
# URL is surely the one of the repository.
ABSENT_HINTS = ("returned error: 403", "returned error: 404", "not found")
# The SSH endpoints some hosts offer on port 443, and the host that serves the same repositories over HTTPS.
SSH_ONLY_HOSTS = {"ssh.github.com": "github.com", "altssh.gitlab.com": "gitlab.com", "altssh.bitbucket.org": "bitbucket.org"}
# The hosts that serve over HTTPS the same path as over SSH. On another server the path can differ.
SAME_PATH_HOSTS = ("github.com", "gitlab.com", "bitbucket.org", "codeberg.org")
# [user@]host:path. A host of one letter is a Windows drive.
SCP_LIKE_URL = re.compile(r"^(?:[^@/\\]+@)?(?P<host>[^:/\\]{2,}):(?P<path>.+)$")
# How this machine reaches the network, the only settings of the user the anonymous check keeps.
NETWORK_SETTINGS = ("proxy", "sslCAInfo", "sslCAPath", "sslBackend", "sslVerify", "schannelCheckRevoke")
PATH_SETTINGS = ("sslCAInfo", "sslCAPath")
# The same in the environment. GIT_SSL_CERT and GIT_SSL_KEY are credentials of the user, so they stay out.
NETWORK_VARIABLES = ("GIT_EXEC_PATH", "GIT_SSL_CAINFO", "GIT_SSL_CAPATH", "GIT_SSL_NO_VERIFY", "GIT_SSL_VERSION")
PATH_VARIABLES = ("GIT_SSL_CAINFO", "GIT_SSL_CAPATH")


def run_git(directory, *arguments, environment=None, timeout=None):
    return subprocess.run(["git", "-C", directory, *arguments], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False, env=environment, timeout=timeout)


def ssh_host(alias):
    """The real host behind an alias of ~/.ssh/config (``git@github-work:...``)."""
    if alias.startswith("-"):
        return alias
    try:
        result = subprocess.run(["ssh", "-G", alias], capture_output=True, text=True, encoding="utf-8",
                                errors="replace", check=False, timeout=CHECK_TIMEOUT_SECONDS)
    except (OSError, subprocess.TimeoutExpired):
        return alias
    for line in result.stdout.splitlines():
        name, _, value = line.partition(" ")
        if name == "hostname" and value.strip():
            return value.strip()
    return alias


def anonymous_url(url):
    """(URL where a visitor without an account would read ``url``, whether it is surely the same repository), or
    None for a folder of this machine."""
    if "://" in url:
        parts = urlsplit(url)
        if parts.scheme == "file":
            return None
        if parts.scheme in ("http", "https"):
            return urlunsplit((parts.scheme, parts.netloc.rpartition("@")[2], parts.path, "", "")), True
        host, path = parts.hostname or "", parts.path
    else:
        match = SCP_LIKE_URL.match(url)
        if not match:
            return None
        host, path = match.group("host"), match.group("path")
    host = ssh_host(host)
    host = SSH_ONLY_HOSTS.get(host, host)
    return f"https://{host}/{path.lstrip('/')}", host in SAME_PATH_HOSTS


def path_from(project_root, path):
    """``path`` as Git reads it in the project: the check runs in another folder."""
    return path if path.startswith("/") else os.path.join(os.path.abspath(project_root), path)


def write_anonymous_configuration(home, project_root, target):
    """A Git configuration without credentials nor URL rewrites, with the network settings this machine uses for
    ``target`` (also the ones of ``http.<url>.*``)."""
    lines = ["[credential]", "\thelper =", "[http]"]
    for name in NETWORK_SETTINGS:
        kind = ("--type=path",) if name in PATH_SETTINGS else ()
        value = run_git(project_root, "config", *kind, "--get-urlmatch", f"http.{name}", target).stdout.strip()
        if value:
            if name in PATH_SETTINGS:
                value = path_from(project_root, value)
            escaped = value.replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'\t{name} = "{escaped}"')
    path = os.path.join(home, ".gitconfig")
    with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def anonymous_environment(home, project_root):
    """The environment of a visitor: no askpass, no configuration of the system, of a repository around ``home`` nor
    injected, and an empty home (no .netrc)."""
    environment = {name: value for name, value in os.environ.items()
                   if not name.startswith("GIT_") or name in NETWORK_VARIABLES}
    for name in PATH_VARIABLES:
        if environment.get(name):
            environment[name] = path_from(project_root, environment[name])
    environment.pop("SSH_ASKPASS", None)
    environment.update({"HOME": home, "XDG_CONFIG_HOME": os.path.join(home, ".config"), "GIT_TERMINAL_PROMPT": "0",
                        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CEILING_DIRECTORIES": os.path.dirname(os.path.realpath(home)),
                        "LC_ALL": "C", "LANGUAGE": "C"})
    return environment


def url_visibility(project_root, url):
    """(PRIVATE, PUBLIC or UNKNOWN, why it is unknown) of one URL of a remote."""
    anonymous = anonymous_url(url)
    if anonymous is None:
        return PRIVATE, ""
    target, same_repository = anonymous
    with tempfile.TemporaryDirectory(prefix="agent-ready-visibility-") as home:
        write_anonymous_configuration(home, project_root, target)
        try:
            result = run_git(home, "ls-remote", "--heads", "--", target, environment=anonymous_environment(home, project_root),
                             timeout=CHECK_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            return UNKNOWN, f"{target} gave no answer in {CHECK_TIMEOUT_SECONDS} seconds"
    if result.returncode == 0:
        return PUBLIC, ""
    reason = result.stderr.strip()
    if any(hint in reason.lower() for hint in ACCOUNT_HINTS):
        return PRIVATE, ""
    if any(hint in reason.lower() for hint in ABSENT_HINTS):
        if same_repository:
            return PRIVATE, ""
        return UNKNOWN, f"{target} shows nothing, but this server may publish the repository at another address"
    return UNKNOWN, reason.splitlines()[-1] if reason else f"git ls-remote {target} failed"


def remote_visibility(project_root, remote):
    """(visibility, reason) of where ``remote`` pushes. With several push URLs, the most exposed one decides."""
    listed = run_git(project_root, "remote", "get-url", "--push", "--all", remote)
    urls = [line.strip() for line in listed.stdout.splitlines() if line.strip()]
    if listed.returncode != 0 or not urls:
        return UNKNOWN, f"the push URL of {remote} could not be read"
    answers = [url_visibility(project_root, url) for url in urls]
    for visibility in (PUBLIC, UNKNOWN):
        for answer in answers:
            if answer[0] == visibility:
                return answer
    return PRIVATE, ""
