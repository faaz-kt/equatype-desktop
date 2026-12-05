import sys

try:
    import tkinter  # noqa: F401
except ImportError:
    sys.stderr.write("EquaType needs tkinter, which comes with the python.org installer.\n"
                     "On Linux install it with: sudo apt install python3-tk\n")
    sys.exit(1)

from .app import main

main()
