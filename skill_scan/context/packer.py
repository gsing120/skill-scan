"""Walk, filter, rank and select files under a token budget."""
import os
import time

from .ignore import IgnoreRules

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv",
             "dist", "build", ".next", "target", ".tox", ".mypy_cache"}
LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock",
             "poetry.lock", "Pipfile.lock", "composer.lock", "Gemfile.lock",
             "go.sum", "flake.lock"}
BINARY_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf",
               ".zip", ".gz", ".tar", ".xz", ".bz2", ".7z", ".exe", ".dll",
               ".so", ".dylib", ".o", ".a", ".class", ".jar", ".woff",
               ".woff2", ".ttf", ".otf", ".eot", ".mp3", ".mp4", ".mov",
               ".wav", ".bin", ".pyc", ".db", ".sqlite", ".parquet"}
MANIFESTS = {"pyproject.toml", "package.json", "Cargo.toml", "go.mod",
             "requirements.txt", "setup.py", "Gemfile", "composer.json",
             "pom.xml", "build.gradle", "Makefile", "Dockerfile"}
ENTRY_NAMES = {"main.py", "app.py", "index.js", "index.ts", "main.js",
               "main.ts", "main.go", "main.rs", "cli.py", "__main__.py",
               "server.py", "index.html"}
MAX_FILE_BYTES = 512_000


def estimate_tokens(text):
    """Rough token estimate: ~4 chars/token, at least 1 for non-empty text.

    Deliberately simple and dependency-free. It is an estimate for
    budgeting, not a tokenizer; leave headroom for your model.
    """
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def rank_key(entry, now=None):
    """Lower sorts first: README, manifests, entry points, then recent/small."""
    now = now or time.time()
    name = os.path.basename(entry["path"])
    depth = entry["path"].count("/")
    if name.lower().startswith("readme"):
        tier = 0
    elif name in MANIFESTS:
        tier = 1
    elif name in ENTRY_NAMES or depth == 0:
        tier = 2
    elif name.lower().endswith((".md", ".rst", ".txt")):
        tier = 3
    else:
        tier = 4
    age_days = max(0.0, (now - entry["mtime"]) / 86400)
    # Recent files win within a tier; small files win ties. Age is capped
    # so a very old file is not infinitely penalised.
    return (tier, min(age_days, 365), entry["tokens"], entry["path"])


def collect(root):
    """Return (candidates, dropped). Candidates carry text and tokens."""
    root = os.path.abspath(root)
    rules = IgnoreRules.from_files(root)
    candidates, dropped = [], []

    def drop(rel, reason):
        dropped.append({"path": rel, "reason": reason})

    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        kept_dirs = []
        for dirname in sorted(dirnames):
            rel = dirname if rel_dir == "." else f"{rel_dir}/{dirname}"
            rel = rel.replace(os.sep, "/")
            if dirname in SKIP_DIRS:
                drop(rel + "/", "skipped directory")
            elif rules.is_ignored(rel, is_dir=True):
                drop(rel + "/", "ignored by .gitignore/.contextignore")
            else:
                kept_dirs.append(dirname)
        dirnames[:] = kept_dirs

        for filename in sorted(filenames):
            rel = filename if rel_dir == "." else f"{rel_dir}/{filename}"
            rel = rel.replace(os.sep, "/")
            path = os.path.join(dirpath, filename)
            if filename in LOCKFILES:
                drop(rel, "lockfile")
                continue
            if os.path.splitext(filename)[1].lower() in BINARY_EXTS:
                drop(rel, "binary file")
                continue
            if rules.is_ignored(rel):
                drop(rel, "ignored by .gitignore/.contextignore")
                continue
            try:
                size = os.path.getsize(path)
                if size > MAX_FILE_BYTES:
                    drop(rel, f"too large ({size} bytes)")
                    continue
                with open(path, "rb") as fh:
                    raw = fh.read()
            except OSError as exc:
                drop(rel, f"unreadable ({exc.strerror or exc})")
                continue
            if b"\x00" in raw[:8192]:
                drop(rel, "binary content")
                continue
            text = raw.decode("utf-8", errors="replace")
            candidates.append({
                "path": rel,
                "tokens": estimate_tokens(text),
                "bytes": size,
                "mtime": os.path.getmtime(path),
                "text": text,
            })
    return candidates, dropped


def pack(root, budget, now=None):
    """Select ranked candidates until the token budget is spent."""
    candidates, dropped = collect(root)
    candidates.sort(key=lambda e: rank_key(e, now=now))
    selected, used = [], 0
    for entry in candidates:
        if used + entry["tokens"] <= budget:
            selected.append(entry)
            used += entry["tokens"]
        else:
            dropped.append({
                "path": entry["path"],
                "reason": f"over budget ({entry['tokens']} tokens, "
                          f"{budget - used} left)",
                "tokens": entry["tokens"],
            })
    return {"root": os.path.abspath(root), "budget": budget,
            "used_tokens": used, "selected": selected, "dropped": dropped}


def render_markdown(result):
    lines = [
        "# Context bundle",
        "",
        f"Budget: {result['budget']} tokens. "
        f"Used: {result['used_tokens']} tokens across "
        f"{len(result['selected'])} file(s). "
        f"Dropped: {len(result['dropped'])}.",
        "",
    ]
    for entry in result["selected"]:
        lines.append(f"## {entry['path']} ({entry['tokens']} tokens)")
        lines.append("")
        lines.append("```")
        lines.append(entry["text"].rstrip("\n"))
        lines.append("```")
        lines.append("")
    if result["dropped"]:
        lines.append("## Dropped")
        lines.append("")
        for item in result["dropped"]:
            lines.append(f"- {item['path']}: {item['reason']}")
        lines.append("")
    return "\n".join(lines)


def render_manifest(result):
    return {
        "root": result["root"],
        "budget": result["budget"],
        "used_tokens": result["used_tokens"],
        "selected": [{"path": e["path"], "tokens": e["tokens"],
                      "bytes": e["bytes"]} for e in result["selected"]],
        "dropped": result["dropped"],
    }
