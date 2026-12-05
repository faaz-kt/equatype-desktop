"""Helpers for tests that compare the Python port with the real Java (the 'oracle')."""
import os
import subprocess

_HERE = os.path.dirname(os.path.abspath(__file__))
ORACLE = os.environ.get("EQUATYPE_ORACLE", os.path.join(_HERE, "..", "..", "testing", "stubs", "out"))
HAVE = os.path.isdir(ORACLE)


def run(cls, stdin=""):
    r = subprocess.run(["java", "-Dstdout.encoding=UTF-8", "-Dfile.encoding=UTF-8", "-cp", ORACLE,
                        "com.faaz.mathboard." + cls], input=stdin.encode("utf-8"),
                       capture_output=True, timeout=600)
    return r.stdout.decode("utf-8").replace("\r\n", "\n")      # Java prints CRLF on Windows


def server(cls, lines):
    """Send one line per query to a *Server class; return the results (lines starting with R)."""
    out = run(cls, "".join(l + "\n" for l in lines))
    res = [l[1:] for l in out.split("\n") if l.startswith("R")]
    assert len(res) == len(lines), "oracle answered %d of %d" % (len(res), len(lines))
    return res
