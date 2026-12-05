"""pytest wrapper: runs the real injection test only when EQUATYPE_INJECT=1 (needs pynput,
tkinter and a desktop). BLOCKED rows are skipped with their reason, never passed."""
import json, os, subprocess, sys
import pytest

pytestmark = pytest.mark.skipif(os.environ.get("EQUATYPE_INJECT") != "1",
                                reason="set EQUATYPE_INJECT=1 to run the real injection test")


def test_injection(tmp_path):
    here = os.path.dirname(os.path.abspath(__file__))
    r = subprocess.run([sys.executable, os.path.join(here, "inject", "runner.py"), str(tmp_path)],
                       capture_output=True, text=True, timeout=900)
    print(r.stdout)
    rows = json.load(open(tmp_path / "results.json", encoding="utf-8"))["rows"]
    bad = [x for x in rows if x["status"] == "FAIL"]
    assert not bad, bad
    if any(x["status"] == "BLOCKED" for x in rows):
        pytest.skip("; ".join(x["detail"] for x in rows if x["status"] == "BLOCKED")[:300])
