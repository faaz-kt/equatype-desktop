import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests import fuzz


def test_fuzz_quick():
    for mode in ("word", "plain"):
        assert fuzz.worker((424242, 3000, mode)) == []
