"""Minimal .env parser. Values stay in memory only; callers must never
put them in findings, logs, or output."""
import re

_KEY_RE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_.-]*)\s*=(.*)$")


def parse_env_text(text):
    """Return (values, duplicates, malformed_line_numbers).

    values is an ordered dict of key -> raw value (quotes stripped).
    Duplicate keys keep the last value, matching common dotenv behaviour,
    and are reported by name. Malformed lines are reported by number only,
    never by content, so a stray secret on a bad line cannot leak.
    """
    values = {}
    duplicates = []
    malformed = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _KEY_RE.match(line)
        if not match:
            malformed.append(lineno)
            continue
        key, value = match.group(1), match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            # Strip an unquoted trailing comment: KEY=value # note
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        if key in values and key not in duplicates:
            duplicates.append(key)
        values[key] = value
    return values, duplicates, malformed


def parse_env_file(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return parse_env_text(fh.read())
