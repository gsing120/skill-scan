"""Gitignore-lite matching.

Supports the common subset: blank lines and # comments, directory patterns
(``build/``), basename globs (``*.log``), path globs (``docs/*.tmp``),
``**`` for any depth, leading ``/`` anchoring to the root, and ``!``
negation. It is not a full git implementation; nested .gitignore files
below the root are not read.
"""
import os
import re


def _glob_match(path, pattern):
    """fnmatch, but * and ? do not cross /; ** crosses directories."""
    out, i = [], 0
    while i < len(pattern):
        ch = pattern[i]
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif ch == "*":
            out.append("[^/]*")
            i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        elif ch == "[":
            j = pattern.find("]", i)
            if j == -1:
                out.append(re.escape(ch))
                i += 1
            else:
                out.append(pattern[i:j + 1])
                i = j + 1
        else:
            out.append(re.escape(ch))
            i += 1
    return re.fullmatch("".join(out), path) is not None


class IgnoreRules:
    def __init__(self, patterns):
        self.rules = []  # (negated, dir_only, anchored, pattern)
        for raw in patterns:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            negated = line.startswith("!")
            if negated:
                line = line[1:]
            dir_only = line.endswith("/")
            if dir_only:
                line = line[:-1]
            anchored = line.startswith("/") or "/" in line.rstrip("/")
            line = line.lstrip("/")
            if line:
                self.rules.append((negated, dir_only, anchored, line))

    @classmethod
    def from_files(cls, root, names=(".gitignore", ".contextignore")):
        patterns = []
        for name in names:
            path = os.path.join(root, name)
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    patterns.extend(fh.read().splitlines())
            except OSError:
                continue
        return cls(patterns)

    def _matches(self, rel_path, is_dir):
        ignored = False
        parts = rel_path.split("/")
        for negated, dir_only, anchored, pattern in self.rules:
            if dir_only and not is_dir and not self._under_dir(rel_path, pattern, anchored):
                continue
            if self._match_one(rel_path, parts, pattern, anchored):
                ignored = not negated
        return ignored

    @staticmethod
    def _under_dir(rel_path, pattern, anchored):
        parts = rel_path.split("/")[:-1]
        for i in range(len(parts)):
            candidate = "/".join(parts[: i + 1])
            if IgnoreRules._match_one(candidate, parts[: i + 1], pattern, anchored):
                return True
        return False

    @staticmethod
    def _match_one(rel_path, parts, pattern, anchored):
        if anchored:
            return _glob_match(rel_path, pattern) or _glob_match(
                rel_path, pattern + "/**")
        # Unanchored: match the full path, the basename, or any suffix path.
        if _glob_match(rel_path, pattern) or _glob_match(parts[-1], pattern):
            return True
        for i in range(1, len(parts)):
            if _glob_match("/".join(parts[i:]), pattern):
                return True
        # Directory name anywhere in the path.
        return any(_glob_match(part, pattern) for part in parts[:-1])

    def is_ignored(self, rel_path, is_dir=False):
        return self._matches(rel_path.replace(os.sep, "/"), is_dir)
