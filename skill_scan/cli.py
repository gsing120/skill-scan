"""Command line entry point: skill-scan [path] [--json] [--fail-under N]

Subcommands (vendored sibling tools, one toolchain):
  skill-scan agentmd ...   lint AGENTS.md / CLAUDE.md (agentmd-lint)
  skill-scan context ...   pack a repo under a token budget (context-budget)
  skill-scan env ...       check .env against .env.example (env-doctor)
Bare `skill-scan <path>` still scans a skill, unchanged.
"""
import argparse
import json
import sys

from .scanner import scan

_SUBCOMMANDS = ("agentmd", "context", "env")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in _SUBCOMMANDS:
        name, rest = argv[0], argv[1:]
        if name == "agentmd":
            from .agentmd.cli import main as tool_main
        elif name == "context":
            from .context.cli import main as tool_main
        else:
            from .env.cli import main as tool_main
        return tool_main(rest)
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
