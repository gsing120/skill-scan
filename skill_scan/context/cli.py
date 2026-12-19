"""Command line entry point: context-budget [path] [--budget N] [--json] [-o FILE]"""
import argparse
import json
import sys

from .packer import pack, render_manifest, render_markdown


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="skill-scan context",
        description="Pack a repo into one markdown bundle under a token "
                    "budget, for pasting into an AI agent's context. "
                    "Respects .gitignore and .contextignore, skips "
                    "binaries, lockfiles and node_modules, and ranks "
                    "README, manifests and entry points first.")
    parser.add_argument("path", nargs="?", default=".",
                        help="Repository directory to pack (default: .)")
    parser.add_argument("--budget", type=int, default=32000, metavar="N",
                        help="Token budget (default: 32000)")
    parser.add_argument("--json", action="store_true",
                        help="Emit a JSON manifest instead of the bundle: "
                             "per-file tokens and what was dropped and why")
    parser.add_argument("-o", "--output", metavar="FILE",
                        help="Write output to FILE instead of stdout")
    args = parser.parse_args(argv)

    if args.budget <= 0:
        parser.error("--budget must be positive")

    result = pack(args.path, args.budget)
    output = (json.dumps(render_manifest(result), indent=2) + "\n"
              if args.json else render_markdown(result))

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(output)
        print(f"context-budget: {len(result['selected'])} file(s), "
              f"{result['used_tokens']}/{args.budget} tokens, "
              f"{len(result['dropped'])} dropped -> {args.output}",
              file=sys.stderr)
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
