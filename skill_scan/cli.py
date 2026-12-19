"""Command line entry point: skill-scan [path] [--json] [--fail-under N]"""
import argparse
import json
import sys

from .scanner import scan


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="skill-scan",
        description="Static safety scanner for agent skills. "
                    "Checks a skill folder for exfiltration, secret access, "
                    "remote execution, hidden text and override language "
                    "before you install it.")
    parser.add_argument("path", nargs="?", default=".",
                        help="Skill directory or file to scan (default: .)")
    parser.add_argument("--json", action="store_true",
                        help="Emit machine-readable JSON")
    parser.add_argument("--fail-under", type=int, default=70, metavar="N",
                        help="Exit 1 if score is below N (default: 70)")
    args = parser.parse_args(argv)

    result = scan(args.path)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"skill-scan: {result['files_scanned']} file(s), "
              f"score {result['score']}/100 ({result['verdict']})")
        for f in result["findings"]:
            print(f"  [{f['severity'].upper()}] {f['rule']} "
                  f"{f['file']}:{f['line']} {f['message']}")
            print(f"      {f['evidence']}")
        if not result["findings"]:
            print("  No findings. Still read the skill before trusting it.")
    return 0 if result["score"] >= args.fail_under else 1


if __name__ == "__main__":
    sys.exit(main())
