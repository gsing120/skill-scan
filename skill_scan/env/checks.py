"""Checks. Every finding carries a key name and a message only.
No finding ever contains a value."""
import re
import subprocess
from urllib.parse import urlparse

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_BOOL_VALUES = {"true", "false", "1", "0", "yes", "no", "on", "off"}
_BOOL_PREFIXES = ("IS_", "HAS_", "ENABLE_", "DISABLE_", "ALLOW_", "USE_")
_BOOL_SUFFIXES = ("_ENABLED", "_DISABLED", "_DEBUG", "_VERBOSE")
_BOOL_EXACT = {"DEBUG", "VERBOSE"}


def _finding(file, key, code, severity, message):
    return {"file": file, "key": key, "code": code,
            "severity": severity, "message": message}


def format_problem(key, value):
    """Validate a value's format based on its key name.
    Returns a problem message, or None. The message never echoes the value."""
    upper = key.upper()
    if upper == "PORT" or upper.endswith("_PORT"):
        if not value.isdigit() or not (1 <= int(value) <= 65535):
            return "expected a port number between 1 and 65535"
        return None
    if "URL" in upper or "URI" in upper or upper.endswith("_ENDPOINT"):
        parsed = urlparse(value)
        if not parsed.scheme or not parsed.netloc:
            return "expected a URL with a scheme and host, e.g. https://example.com"
        return None
    if "EMAIL" in upper:
        if not _EMAIL_RE.match(value):
            return "expected an email address"
        return None
    if (upper in _BOOL_EXACT or upper.startswith(_BOOL_PREFIXES)
            or upper.endswith(_BOOL_SUFFIXES)):
        if value.lower() not in _BOOL_VALUES:
            return "expected a boolean (true/false, 1/0, yes/no, on/off)"
        return None
    return None


def check_against_example(example_values, env_values, env_label,
                          duplicates=(), malformed=()):
    findings = []
    for key in example_values:
        if key not in env_values:
            findings.append(_finding(
                env_label, key, "missing", "error",
                "present in example but missing from this file"))
    for key, value in env_values.items():
        if key not in example_values:
            findings.append(_finding(
                env_label, key, "extra", "warning",
                "not in example file; document it or remove it"))
        if value == "":
            findings.append(_finding(
                env_label, key, "empty", "error", "value is empty"))
        else:
            problem = format_problem(key, value)
            if problem:
                findings.append(_finding(
                    env_label, key, "format", "error", problem))
    for key in duplicates:
        findings.append(_finding(
            env_label, key, "duplicate", "warning",
            "defined more than once; last value wins"))
    for lineno in malformed:
        findings.append(_finding(
            env_label, None, "malformed", "warning",
            f"line {lineno} is not KEY=value and was ignored"))
    return findings


def git_tracked(path):
    """True if git tracks this file, False if not, None if git or a repo
    is unavailable. Never reads file contents."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "--error-unmatch", "--", path],
            capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode == 0:
        return True
    # Distinguish "not tracked" from "not a repo": check repo presence.
    try:
        probe = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"],
                               capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return False if probe.returncode == 0 else None


def check_committed(env_label, path):
    if git_tracked(path):
        return [_finding(
            env_label, None, "committed", "warning",
            "this env file is tracked by git; secrets in it are in history. "
            "Remove it from git, rotate anything real, and gitignore it")]
    return []
