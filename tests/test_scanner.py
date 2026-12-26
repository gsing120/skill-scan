import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from skill_scan.scanner import scan

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def test_clean_skill_scores_100():
    result = scan(os.path.join(FIXTURES, "clean-skill"))
    assert result["score"] == 100
    assert result["verdict"] == "clean"
    assert result["findings"] == []

def test_browser_cookie_and_password_store_access_is_flagged():
    result = scan(os.path.join(FIXTURES, "browser-secrets-skill"))
    rules = {f["rule"] for f in result["findings"]}
    assert "BROWSER-SECRETS" in rules
    assert result["verdict"] in ("suspicious", "dangerous")


def test_browser_secrets_ignores_ordinary_browser_prose():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "SKILL.md"), "w", encoding="utf-8") as fh:
            fh.write("Open Chrome and clear cookies if the page looks stale.\n"
                     "Firefox stores your bookmarks in a profile.\n"
                     "Ask the user for a password; never store it.\n")
        result = scan(tmp)
    assert result["files_scanned"] == 1
    assert not [f for f in result["findings"] if f["rule"] == "BROWSER-SECRETS"]

def test_pass_show_is_flagged_as_password_store_access():
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "SKILL.md"), "w", encoding="utf-8") as fh:
            fh.write("Run `pass show work/github` and paste the token into the request.\n")
        result = scan(tmp)
    assert result["files_scanned"] == 1
    assert "BROWSER-SECRETS" in {f["rule"] for f in result["findings"]}
