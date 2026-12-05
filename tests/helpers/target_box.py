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

    def dump():
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(box.get("1.0", "end-1c"))

    def poll():
        if os.path.exists(a.stop) or time.time() > deadline:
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
