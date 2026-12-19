"""Vendored sibling tools exposed as skill-scan subcommands."""
import contextlib
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from skill_scan.cli import main


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def test_bare_scan_still_works():
    fixtures = os.path.join(os.path.dirname(__file__), "fixtures")
    code, out, _ = run([os.path.join(fixtures, "clean-skill")])
    assert code == 0
    assert "score 100/100" in out


def test_agentmd_lints_instruction_file():
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "AGENTS.md")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("# Project\n\nRun `make test` before committing.\n"
                     "Never edit generated files.\n")
        code, out, _ = run(["agentmd", f, "--json"])
        assert code in (0, 1)
        assert json.loads(out)


def test_context_packs_under_budget():
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "README.md"), "w", encoding="utf-8") as fh:
            fh.write("# Demo\n\nHello context.\n")
        code, out, _ = run(["context", tmp, "--budget", "1000", "--json"])
        assert code == 0
        assert "README.md" in out


def test_env_checks_against_example_without_values():
    with tempfile.TemporaryDirectory() as tmp:
        env = os.path.join(tmp, ".env")
        example = os.path.join(tmp, ".env.example")
        with open(example, "w", encoding="utf-8") as fh:
            fh.write("API_KEY=\nPORT=8080\n")
        with open(env, "w", encoding="utf-8") as fh:
            fh.write("API_KEY=supersecretvalue\nPORT=8080\n")
        code, out, err = run(["env", env, "--example", example, "--json"])
        assert code == 0
        assert "supersecretvalue" not in out + err
