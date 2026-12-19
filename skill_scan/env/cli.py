"""Command line entry point.

  env-doctor                          check .env against .env.example
  env-doctor .env .env.local          check several files
  env-doctor --example .env.sample    custom example file
  env-doctor --json                   machine-readable, for CI
  env-doctor --strict                 warnings also fail

Exit codes: 0 = ok, 1 = errors found (or warnings with --strict),
2 = a file could not be read. Output contains key names only, never values.
"""
import argparse
import json
import os
import sys

from .checks import check_against_example, check_committed
from .parser import parse_env_file


def run(example_path, env_paths):
    example_values, _, _ = parse_env_file(example_path)
    findings = []
    for path in env_paths:
        values, duplicates, malformed = parse_env_file(path)
        findings.extend(check_against_example(
            example_values, values, path, duplicates, malformed))
        findings.extend(check_committed(path, path))
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "example": example_path,
        "files": list(env_paths),
        "ok": errors == 0,
        "summary": {"errors": errors, "warnings": warnings,
                    "keys_in_example": len(example_values)},
        "findings": findings,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="skill-scan env",
        description="Check environment setup against .env.example. "
                    "Reports missing, extra, empty and malformed values "
                    "by key name only. Secret values are never printed.")
    parser.add_argument("env_files", nargs="*", default=[".env"],
                        help="Env file(s) to check (default: .env)")
    parser.add_argument("--example", default=".env.example",
                        help="Example file to compare against "
                             "(default: .env.example)")
    parser.add_argument("--json", action="store_true",
                        help="Emit machine-readable JSON")
    parser.add_argument("--strict", action="store_true",
                        help="Warnings also cause exit code 1")
    args = parser.parse_args(argv)

    for path in [args.example, *args.env_files]:
        if not os.path.isfile(path):
            print(f"env-doctor: cannot read {path}", file=sys.stderr)
            return 2

    result = run(args.example, args.env_files)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for f in result["findings"]:
            where = f["file"] + (f" {f['key']}" if f["key"] else "")
            print(f"[{f['severity'].upper()}] {where}: {f['message']}")
        s = result["summary"]
        if not result["findings"]:
            print(f"env-doctor: OK, {s['keys_in_example']} key(s) checked, "
                  f"no problems found")
        else:
            print(f"env-doctor: {s['errors']} error(s), "
                  f"{s['warnings']} warning(s)")
    if result["summary"]["errors"]:
        return 1
    if args.strict and result["summary"]["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
