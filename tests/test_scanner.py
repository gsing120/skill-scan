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
