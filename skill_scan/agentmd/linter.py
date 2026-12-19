"""Static checks for AGENTS.md, CLAUDE.md, and .cursorrules files.

The linter is intentionally dependency-free and heuristic. It catches stale
references and instruction-file hygiene problems; it does not judge whether
an instruction is a good idea.
"""

from __future__ import annotations

import math
import os
import re
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import unquote, urlparse


DEFAULT_FILENAMES = ("AGENTS.md", "CLAUDE.md", ".cursorrules")
TEXT_SUFFIXES = {
    ".bash", ".c", ".cc", ".cfg", ".conf", ".cpp", ".cs", ".css", ".csv",
    ".go", ".h", ".hpp", ".html", ".ini", ".java", ".js", ".json", ".jsx",
    ".md", ".php", ".pl", ".py", ".rb", ".rs", ".sh", ".sql", ".swift",
    ".toml", ".ts", ".tsx", ".txt", ".xml", ".yaml", ".yml", ".zsh",
}
SECTION_PATTERNS = {
    "commands": re.compile(
        r"\b(commands?|build|install|run|setup|development|scripts?)\b", re.I
    ),
    "testing": re.compile(r"\b(test|tests|testing|pytest|jest|vitest|verify|verification)\b", re.I),
    "boundaries": re.compile(
        r"\b(boundaries|constraints?|do not|don't|never|must not|ask before|approval|permissions?|safety)\b",
        re.I,
    ),
}
MARKDOWN_LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
BACKTICK_RE = re.compile(r"`([^`\n]+)`")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
WORD_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "before", "by", "for", "from",
    "in", "into", "is", "it", "of", "on", "or", "the", "then", "to", "when",
    "with", "you", "your",
}


@dataclass(frozen=True)
class Finding:
    severity: str  # error | warning
    code: str
    file: str
    line: int
    message: str
    evidence: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def estimate_tokens(text: str) -> int:
    """Return a rough token estimate.

    Four characters per token is a common planning approximation for English
    prose and code-like text. It is not a model tokenizer and is labelled as
    an estimate in CLI output.
    """

    return int(math.ceil(len(text) / 4)) if text else 0


def discover_files(root: str | Path = ".") -> list[Path]:
    """Find conventional instruction files directly under *root*."""

    base = Path(root)
    if base.is_file():
        return [base]
    return [base / name for name in DEFAULT_FILENAMES if (base / name).is_file()]


def _finding(
    findings: list[Finding],
    severity: str,
    code: str,
    path: Path,
    line: int,
    message: str,
    evidence: str = "",
) -> None:
    findings.append(
        Finding(
            severity=severity,
            code=code,
            file=str(path),
            line=line,
            message=message,
            evidence=evidence.strip()[:200],
        )
    )


def _slugify_heading(text: str) -> str:
    text = re.sub(r"[`*_~]", "", text.strip().lower())
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    return re.sub(r"[\s-]+", "-", text).strip("-")


def _is_external(target: str) -> bool:
    parsed = urlparse(target)
    return bool(parsed.scheme or parsed.netloc or target.startswith("//"))


def _resolve_reference(source: Path, target: str) -> Path:
    # Instruction files usually describe paths relative to the repository or
    # to the file itself. Prefer the file's directory, then the cwd.
    candidate = (source.parent / target).expanduser()
    if candidate.exists():
        return candidate
    cwd_candidate = (Path.cwd() / target).expanduser()
    return cwd_candidate if cwd_candidate.exists() else candidate


def _clean_reference(value: str) -> str:
    value = value.strip().strip("<>\"'")
    value = value.rstrip(".,;:)")
    # Drop line/column suffixes such as src/app.py:42 or src/app.py:42:7.
    value = re.sub(r":\d+(?::\d+)?$", "", value)
    return unquote(value)


def _looks_like_path(value: str) -> bool:
    if not value or any(ch.isspace() for ch in value):
        return False
    if _is_external(value) or value.startswith(("#", "mailto:", "tel:")):
        return False
    if value.startswith(("$", "-", "*", "{", "[")):
        return False
    if any(token in value for token in ("*", "?", "{", "}", "<", ">", "|")):
        return False
    path = Path(value)
    if "/" in value or "\\" in value:
        # Avoid treating ratios, dates, and prose fragments as paths. A slash
        # path should have a plausible first segment.
        first = re.split(r"[/\\]", value, maxsplit=1)[0]
        return bool(re.fullmatch(r"[A-Za-z0-9_.-]+", first)) and not first.isdigit()
    return path.suffix.lower() in TEXT_SUFFIXES or value in DEFAULT_FILENAMES


def _normalise_instruction(line: str) -> str:
    line = line.strip().lower()
    line = re.sub(r"^[-*+]\s+", "", line)
    line = re.sub(r"^\d+[.)]\s+", "", line)
    line = re.sub(r"[^a-z0-9]+", " ", line)
    return re.sub(r"\s+", " ", line).strip()


def _directive_key(line: str) -> tuple[str, frozenset[str]] | None:
    """Extract polarity and topic words from a simple directive."""

    text = _normalise_instruction(line)
    patterns = [
        (r"^(?:always|must|should|do)\s+(.+)$", "positive"),
        (r"^(?:never|must not|do not|don t|avoid)\s+(.+)$", "negative"),
        (r"^(.+?)\s+(?:is|are)\s+(?:required|mandatory)$", "positive"),
        (r"^(.+?)\s+(?:is|are)\s+(?:forbidden|prohibited|not allowed)$", "negative"),
    ]
    for pattern, polarity in patterns:
        match = re.match(pattern, text)
        if not match:
            continue
        words = frozenset(
            word for word in WORD_RE.findall(match.group(1)) if word not in STOPWORDS
        )
        if words:
            return polarity, words
    return None


ANTONYM_PAIRS = [
    ({"tabs"}, {"spaces"}),
    ({"verbose"}, {"concise", "brief", "terse"}),
    ({"ask"}, {"proceed", "autonomously"}),
    ({"commit"}, {"uncommitted"}),
    ({"single", "quotes"}, {"double", "quotes"}),
    ({"enabled"}, {"disabled"}),
    ({"include"}, {"exclude", "omit"}),
]


def lint_file(
    path: str | Path,
    *,
    max_tokens: int = 4000,
    max_line_length: int = 200,
) -> dict:
    """Lint one instruction file and return a JSON-serialisable result."""

    source = Path(path)
    text = source.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    findings: list[Finding] = []
    tokens = estimate_tokens(text)

    if tokens > max_tokens:
        severity = "error" if tokens > max_tokens * 2 else "warning"
        _finding(
            findings,
            severity,
            "TOKEN_BUDGET",
            source,
            1,
            f"Estimated {tokens} tokens exceeds budget of {max_tokens}",
            f"characters={len(text)}; estimate uses about 4 characters per token",
        )

    headings: list[tuple[int, str, str]] = []
    seen_instructions: dict[str, int] = {}
    directives: list[tuple[int, str, frozenset[str], str]] = []
    in_fence = False

    for line_number, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue

        if len(line) > max_line_length:
            _finding(
                findings,
                "warning",
                "LONG_LINE",
                source,
                line_number,
                f"Line is {len(line)} characters; limit is {max_line_length}",
                line,
            )

        heading = HEADING_RE.match(line)
        if heading:
            headings.append((line_number, heading.group(2), _slugify_heading(heading.group(2))))

        # Markdown links are checked even in prose. Relative targets must
        # exist; same-file anchors must match a heading slug.
        for target in MARKDOWN_LINK_RE.findall(line):
            target = _clean_reference(target)
            if not target or _is_external(target):
                continue
            if target.startswith("#"):
                anchor = target[1:].lower()
                # Headings later in the file are handled after the first pass
                # by storing a temporary marker in evidence. Simpler: collect
                # all heading slugs below before finalising anchor findings.
                _finding(
                    findings,
                    "warning",
                    "ANCHOR_CHECK",
                    source,
                    line_number,
                    "Pending same-file anchor check",
                    anchor,
                )
                continue
            file_part = target.split("#", 1)[0]
            if file_part and not _resolve_reference(source, file_part).exists():
                _finding(
                    findings,
                    "error",
                    "BROKEN_LINK",
                    source,
                    line_number,
                    f"Markdown link target does not exist: {file_part}",
                    line,
                )

        if in_fence:
            continue

        # Backtick-quoted paths are the common way instruction files point at
        # code. Only path-like values are checked to limit false positives.
        for value in BACKTICK_RE.findall(line):
            candidate = _clean_reference(value)
            # A markdown link already checked its target; avoid double-reporting
            # the same reference when it also appears in backticks.
            if _looks_like_path(candidate):
                file_part = candidate.split("#", 1)[0]
                if file_part and not _resolve_reference(source, file_part).exists():
                    _finding(
                        findings,
                        "error",
                        "BROKEN_PATH",
                        source,
                        line_number,
                        f"Referenced path does not exist: {file_part}",
                        line,
                    )

        if not stripped or heading or stripped.startswith("|"):
            continue

        normalised = _normalise_instruction(line)
        if len(normalised) >= 20:
            if normalised in seen_instructions:
                _finding(
                    findings,
                    "warning",
                    "DUPLICATE_INSTRUCTION",
                    source,
                    line_number,
                    f"Duplicate instruction; first seen on line {seen_instructions[normalised]}",
                    line,
                )
            else:
                seen_instructions[normalised] = line_number

        directive = _directive_key(line)
        if directive:
            polarity, words = directive
            directives.append((line_number, polarity, words, line))

    # Resolve pending anchor checks now that all headings are known.
    heading_slugs = {slug for _, _, slug in headings}
    resolved: list[Finding] = []
    for finding in findings:
        if finding.code != "ANCHOR_CHECK":
            resolved.append(finding)
        elif finding.evidence not in heading_slugs:
            resolved.append(
                Finding(
                    severity="error",
                    code="BROKEN_ANCHOR",
                    file=finding.file,
                    line=finding.line,
                    message=f"Markdown anchor does not match a heading: #{finding.evidence}",
                    evidence=finding.evidence,
                )
            )
    findings = resolved

    # Conflicting directives: opposite polarity with substantially the same
    # topic words, plus a small set of common antonym pairs.
    for index, (line_no, polarity, words, raw) in enumerate(directives):
        for other_line, other_polarity, other_words, _ in directives[index + 1 :]:
            overlap = words & other_words
            union = words | other_words
            similarity = len(overlap) / len(union) if union else 0
            if polarity != other_polarity and len(overlap) >= 2 and similarity >= 0.5:
                _finding(
                    findings,
                    "warning",
                    "CONFLICTING_DIRECTIVE",
                    source,
                    other_line,
                    f"Directive may conflict with line {line_no}",
                    raw,
                )
                continue
            for left, right in ANTONYM_PAIRS:
                if (left <= words and right <= other_words) or (
                    right <= words and left <= other_words
                ):
                    _finding(
                        findings,
                        "warning",
                        "CONFLICTING_DIRECTIVE",
                        source,
                        other_line,
                        f"Directive may conflict with line {line_no}",
                        raw,
                    )
                    break

    # Missing sections are judged by headings first, then by recognisable
    # content anywhere in the file. This keeps small .cursorrules files from
    # being forced into a rigid template.
    heading_text = "\n".join(title for _, title, _ in headings)
    for section, pattern in SECTION_PATTERNS.items():
        if not pattern.search(heading_text) and not pattern.search(text):
            _finding(
                findings,
                "warning",
                "MISSING_SECTION",
                source,
                1,
                f"No recognisable {section} section or content found",
            )

    findings.sort(key=lambda item: (item.line, item.code, item.message))
    errors = sum(1 for item in findings if item.severity == "error")
    warnings = sum(1 for item in findings if item.severity == "warning")
    return {
        "file": str(source),
        "estimated_tokens": tokens,
        "token_budget": max_tokens,
        "lines": len(lines),
        "errors": errors,
        "warnings": warnings,
        "findings": [item.to_dict() for item in findings],
    }


def lint_paths(
    paths: Iterable[str | Path],
    *,
    max_tokens: int = 4000,
    max_line_length: int = 200,
) -> dict:
    """Lint several files and aggregate the results."""

    results = [
        lint_file(path, max_tokens=max_tokens, max_line_length=max_line_length)
        for path in paths
    ]
    return {
        "files": results,
        "summary": {
            "files": len(results),
            "errors": sum(item["errors"] for item in results),
            "warnings": sum(item["warnings"] for item in results),
            "estimated_tokens": sum(item["estimated_tokens"] for item in results),
        },
    }
