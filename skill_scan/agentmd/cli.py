"""Command-line interface for agentmd-lint."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .linter import discover_files, lint_paths


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="skill-scan agentmd",
        description=(
            "Lint AGENTS.md, CLAUDE.md, and .cursorrules files for token "
            "budget, stale references, duplicates, conflicts, missing "
            "sections, and overly long lines."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help=(
            "Instruction files or directories to lint. Directories are "
            "searched for AGENTS.md, CLAUDE.md, and .cursorrules. "
            "Defaults to the current directory."
        ),
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=4000,
        help="Estimated token budget per file (default: 4000)",
    )
    parser.add_argument(
        "--max-line-length",
        type=int,
        default=200,
        help="Maximum line length before a warning (default: 200)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 on warnings as well as errors",
    )
    parser.add_argument("--version", action="version", version=f"agentmd-lint {__version__}")
    return parser


def _expand_paths(raw_paths: list[str]) -> tuple[list[Path], list[str]]:
    files: list[Path] = []
    missing: list[str] = []
    for raw in raw_paths or ["."]:
        path = Path(raw)
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            discovered = discover_files(path)
            if discovered:
                files.extend(discovered)
            else:
                missing.append(raw)
        else:
            missing.append(raw)
    # Preserve order while removing duplicates.
    unique: list[Path] = []
    seen: set[str] = set()
    for path in files:
        key = str(path.resolve()) if path.exists() else str(path)
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique, missing


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.max_tokens <= 0:
        parser.error("--max-tokens must be positive")
    if args.max_line_length <= 0:
        parser.error("--max-line-length must be positive")

    files, missing = _expand_paths(args.paths)
    if missing or not files:
        message = {
            "error": "No instruction files found",
            "missing": missing,
            "looked_for": ["AGENTS.md", "CLAUDE.md", ".cursorrules"],
        }
        if args.json:
            print(json.dumps(message, indent=2))
        else:
            print("agentmd-lint: no instruction files found", file=sys.stderr)
            for item in missing:
                print(f"  missing or empty: {item}", file=sys.stderr)
            print(
                "  looked for AGENTS.md, CLAUDE.md, or .cursorrules",
                file=sys.stderr,
            )
        return 2

    result = lint_paths(
        files,
        max_tokens=args.max_tokens,
        max_line_length=args.max_line_length,
    )

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for file_result in result["files"]:
            print(
                f"{file_result['file']}: "
                f"~{file_result['estimated_tokens']} tokens "
                f"(budget {file_result['token_budget']}), "
                f"{file_result['errors']} error(s), "
                f"{file_result['warnings']} warning(s)"
            )
            for finding in file_result["findings"]:
                print(
                    f"  {finding['file']}:{finding['line']} "
                    f"[{finding['severity'].upper()}] {finding['code']}: "
                    f"{finding['message']}"
                )
                if finding["evidence"]:
                    print(f"      {finding['evidence']}")
        summary = result["summary"]
        print(
            f"agentmd-lint: {summary['files']} file(s), "
            f"~{summary['estimated_tokens']} estimated tokens, "
            f"{summary['errors']} error(s), {summary['warnings']} warning(s)"
        )

    if result["summary"]["errors"]:
        return 1
    if args.strict and result["summary"]["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
