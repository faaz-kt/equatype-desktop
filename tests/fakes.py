class FakeSend:
    """Records what would be sent to the OS."""
    def __init__(self):
        self.log = []
    def text(self, s):
        self.log.append(("text", s))
    def key(self, name, times=1):
        self.log.append(("key", name, times))
    def equation_start(self, app=None):
        self.log.append(("equation_start",))
    def equation_build(self, app=None):
        self.log.append(("equation_build",))


class FakeDoc(FakeSend):
    """A tiny text box: applies what is sent to it, so tests can read the final text.
    physical(s) types like a real keyboard would (the listener's engine is told too)."""
    def __init__(self):
        super().__init__()
        self.buf = []
        self.pos = 0
    def text(self, s):
        super().text(s)
        for ch in s:
            self.buf.insert(self.pos, ch)
            self.pos += 1
    def key(self, name, times=1):
        super().key(name, times)
        for _ in range(times):
            if name == "left":
                self.pos = max(0, self.pos - 1)
            elif name == "right":
                self.pos = min(len(self.buf), self.pos + 1)
            elif name == "backspace" and self.pos > 0:
                self.pos -= 1
                del self.buf[self.pos]
            elif name == "enter":
                self.text("\n")
    @property
    def value(self):
        return "".join(self.buf)
    @property
    def before(self):
        return "".join(self.buf[:self.pos])
    @property
    def after(self):
        return "".join(self.buf[self.pos:])
