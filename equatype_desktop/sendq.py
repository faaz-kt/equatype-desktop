"""Sends keys from a worker thread so the window never waits for the operating system.
Same interface as output.Sender; calls run in the order they were made."""
import queue
import threading
import time


class AsyncSender:
    def __init__(self, inner, clock=time.monotonic):
        self.inner = inner
        self.clock = clock
        self.errors = []
        self._q = queue.Queue()
        self._lock = threading.Lock()
        self._pending = 0
        self._grace_until = 0.0
        self._t = threading.Thread(target=self._run, daemon=True)
        self._t.start()

    def _run(self):
        while True:
            item = self._q.get()
            if item is None:
                self._q.task_done()
                return
            name, args = item
            try:
                fn = getattr(self.inner, name, None)
                if fn is not None:
                    fn(*args)
            except Exception as e:                     # a failed key must not kill the sender
                self.errors.append(e)
            finally:
                with self._lock:
                    self._pending -= 1
                    self._grace_until = self.clock() + 0.06
                self._q.task_done()

    def _put(self, name, *args):
        with self._lock:
            self._pending += 1
        self._q.put((name, args))

    def text(self, s):
        self._put("text", s)

    def key(self, name, times=1):
        self._put("key", name, times)

    def equation_start(self, app=None):
        self._put("equation_start", app)

    def equation_build(self, app=None):
        self._put("equation_build", app)

    def lift_shift(self):
        self._put("lift_shift")

    def restore_shift(self):
        self._put("restore_shift")

    @property
    def shift_lifted(self):
        return bool(getattr(self.inner, "shift_lifted", False))

    @property
    def busy_until(self):
        """The key watcher ignores keys until then: ours are in flight or were just sent."""
        with self._lock:
            if self._pending:
                return self.clock() + 0.25
            return max(self._grace_until, getattr(self.inner, "busy_until", 0.0))

    def flush(self, timeout=5.0):
        """Wait until everything queued has been sent (tests and shutdown). True if it did."""
        end = self.clock() + timeout
        while self.clock() < end:
            with self._lock:
                if not self._pending:
                    return True
            time.sleep(0.002)
        return False

    def close(self):
        self.flush(1.0)
        self._q.put(None)
