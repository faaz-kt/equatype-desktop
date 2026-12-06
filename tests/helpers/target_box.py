"""A bare Tk text box in its own process: the thing the injection test types into.

    python target_box.py --out FILE --ready FILE --stop FILE [--timeout SECONDS]

Writes READY (plus a line of facts) to --ready once it is on screen and focused, and the
box's final text to --out when the --stop file appears or the timeout passes.
"""
import argparse
import os
import sys
import time
import tkinter as tk


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ready", required=True)
    ap.add_argument("--stop", required=True)
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--log", default=None, help="write every key event the box gets (diagnostics)")
    a = ap.parse_args()

    root = tk.Tk()
    root.title("EquaType inject target")
    root.geometry("600x200+50+50")
    box = tk.Text(root, font=("Courier", 14))
    box.pack(fill="both", expand=True)
    root.update()
    try:
        root.lift()
        root.attributes("-topmost", True)
        root.update()
        root.focus_force()
        box.focus_force()
        box.focus_set()
    except Exception:
        pass
    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.user32.SetForegroundWindow(root.winfo_id())
        except Exception:
            pass
    if sys.platform == "darwin":
        try:
            import subprocess
            subprocess.run(["osascript", "-e",
                            'tell application "System Events" to set frontmost of every process '
                            'whose unix id is %d to true' % os.getpid()], timeout=5)
        except Exception:
            pass
    root.update()
    deadline = time.time() + a.timeout
    events = []
    last_key = [time.time()]
    stop_seen = [None]
    box.bind("<Key>", lambda e: last_key.__setitem__(0, time.time()), add="+")
    box.bind("<KeyRelease>", lambda e: last_key.__setitem__(0, time.time()), add="+")

    if a.log:
        def seen(e, kind):
            events.append("%.4f %s keysym=%s char=%r text=%r" % (
                time.time(), kind, e.keysym, e.char, box.get("1.0", "end-1c")))
        box.bind("<KeyPress>", lambda e: seen(e, "down"), add="+")
        box.bind("<KeyRelease>", lambda e: seen(e, "up"), add="+")

    def dump():
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(box.get("1.0", "end-1c"))
        if a.log:
            with open(a.log, "w", encoding="utf-8") as f:
                f.write("\n".join(events) + "\n")

    def poll():
        # On a busy machine keys can still be queued for this window when the stop file
        # appears: keep taking them until the box has been quiet for a moment (at most 3 s).
        now = time.time()
        if stop_seen[0] is None and (os.path.exists(a.stop) or now > deadline):
            stop_seen[0] = now
        if stop_seen[0] is not None:
            quiet = now - max(last_key[0], stop_seen[0]) > 0.3
            if quiet or now - stop_seen[0] > 3:
                dump()
                root.destroy()
                return
        root.after(50, poll)

    focused = root.focus_get() is box
    with open(a.ready, "w", encoding="utf-8") as f:
        f.write("READY pid=%d focus_on_box=%s platform=%s tk=%s\n" % (
            os.getpid(), focused, sys.platform, tk.TkVersion))
    root.after(50, poll)
    root.mainloop()


if __name__ == "__main__":
    main()
