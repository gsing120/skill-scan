"""Scan a skill directory (or single file) and produce findings."""
import os

from .rules import COMPILED, HIDDEN_CHARS, WEIGHTS

TEXT_EXTS = {".md", ".txt", ".py", ".js", ".ts", ".sh", ".bash", ".zsh",
             ".json", ".yaml", ".yml", ".toml", ".rb", ".pl", ".ps1", ".bat"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist"}
MAX_BYTES = 2_000_000


def iter_files(root):
    if os.path.isfile(root):
        yield root
        return
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in sorted(filenames):
            if os.path.splitext(name)[1].lower() in TEXT_EXTS:
                yield os.path.join(dirpath, name)


def scan(root):
    findings = []
    files_scanned = 0
    for path in iter_files(root):
        try:
            if os.path.getsize(path) > MAX_BYTES:
                continue
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        files_scanned += 1
        rel = os.path.relpath(path, root) if os.path.isdir(root) else os.path.basename(path)
        for lineno, line in enumerate(lines, 1):
            for ch, label in HIDDEN_CHARS.items():
                if ch in line and not (ch == "\ufeff" and lineno == 1):
                    findings.append({
                        "rule": "HIDDEN-TEXT", "severity": "high",
                        "file": rel, "line": lineno,
                        "message": f"Hidden character: {label}",
                        "evidence": line.strip()[:160],
                    })
                    break
            for rid, sev, pattern, msg in COMPILED:
                if pattern.search(line):
                    findings.append({
                        "rule": rid, "severity": sev, "file": rel,
                        "line": lineno, "message": msg,
                        "evidence": line.strip()[:160],
                    })
    score = max(0, 100 - sum(WEIGHTS[f["severity"]] for f in findings))
    verdict = ("clean" if score == 100 else
               "review" if score >= 70 else
               "suspicious" if score >= 40 else "dangerous")
    return {"root": root, "files_scanned": files_scanned,
            "score": score, "verdict": verdict, "findings": findings}
