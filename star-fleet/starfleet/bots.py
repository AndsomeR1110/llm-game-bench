"""Bot adapters (copied from Neon Hive, unchanged): external processes speaking JSON lines, or in-process Python policies.

Every adapter offers:
    start(init_msg) -> status          status: "ok" | "timeout" | "malformed" | "crashed"
    query(obs)      -> (status, orders, elapsed_ms)
    bank_ms         -> milliseconds left in the per-game time bank

Time rule: each turn a bot has time_limit_ms, plus whatever is left of its time bank
(time_bank_ms per game). Time used beyond time_limit_ms is taken from the bank. An
answer is late only once both are used up; a late answer empties the bank.
    end(final_msg)
    close()
"""

import json
import os
import collections
import queue
import shlex
import signal
import subprocess
import threading
import time


class ProcessBot:
    """Runs one bot as a child process. Talks JSON, one object per line."""

    def __init__(self, cmd, name=None, cwd=None, stderr_path=None, time_limit_ms=100,
                 init_time_limit_ms=3000, max_line_bytes=1_000_000, time_bank_ms=0):
        self.name = name or cmd
        self.cmd = cmd
        self.time_limit = time_limit_ms / 1000.0
        self.bank = time_bank_ms / 1000.0
        self.init_time_limit = init_time_limit_ms / 1000.0
        self.max_line = max_line_bytes
        self._err = open(stderr_path, "wb") if stderr_path else subprocess.DEVNULL
        args = shlex.split(cmd) if isinstance(cmd, str) else list(cmd)
        self.proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._err,
            cwd=cwd, start_new_session=True, bufsize=-1)
        self._q = queue.Queue()          # (arrival_time, line)
        self._held = collections.deque()  # lines read but not yet used (arrived after a deadline)
        self.dead = False
        self.stats = {"ok": 0, "timeout": 0, "malformed": 0, "crashed": 0, "max_ms": 0.0}
        t = threading.Thread(target=self._reader, daemon=True)
        t.start()

    def _reader(self):
        out = self.proc.stdout
        try:
            while True:
                line = out.readline(self.max_line + 1)
                if not line:
                    break
                if len(line) > self.max_line and not line.endswith(b"\n"):
                    # swallow the rest of an over-long line
                    while True:
                        more = out.readline(self.max_line)
                        if not more or more.endswith(b"\n"):
                            break
                    self._q.put((time.perf_counter(), b"\x00TOO_LONG"))
                    continue
                self._q.put((time.perf_counter(), line))
        except Exception:
            pass
        self._q.put((time.perf_counter(), None))

    def _send(self, obj):
        if self.dead:
            return False
        try:
            self.proc.stdin.write((json.dumps(obj, separators=(",", ":")) + "\n").encode())
            self.proc.stdin.flush()
            return True
        except (BrokenPipeError, OSError, ValueError):
            self.dead = True
            return False

    def _next(self, deadline):
        """Next line that arrived no later than `deadline`, or a status string.

        Arrival time is stamped by the reader thread, so an answer that came in on time
        counts even if the engine was busy with another bot at that moment."""
        if self._held:
            item = self._held.popleft()
        else:
            left = deadline - time.perf_counter()
            try:
                item = self._q.get(timeout=left) if left > 0 else self._q.get_nowait()
            except queue.Empty:
                return "timeout"
        if item[0] > deadline:
            self._held.appendleft(item)    # too late for this question; examined (and ignored) later
            return "timeout"
        return item[1]

    def _wait(self, deadline, accept):
        """Read lines until one passes accept(obj) or the deadline passes."""
        malformed = 0
        while True:
            line = self._next(deadline)
            if line == "timeout":
                return ("malformed" if malformed else "timeout"), None
            if line is None:
                self.dead = True
                return "crashed", None
            try:
                # any failure here is the bot's fault: bad UTF-8, bad JSON, nesting too
                # deep (RecursionError), integers too long to parse (ValueError), ...
                obj = json.loads(line.decode("utf-8"))
                ok = accept(obj)
            except Exception:
                malformed += 1
                continue
            if ok is None:          # stale answer to an earlier turn: ignore
                continue
            if ok:
                return "ok", obj
            malformed += 1

    def start(self, init_msg):
        if not self._send(init_msg):
            self.stats["crashed"] += 1
            return "crashed"
        status, _ = self._wait(time.perf_counter() + self.init_time_limit,
                               lambda o: isinstance(o, dict) and o.get("type") == "ready")
        return status

    def begin(self, obs):
        """Send a turn observation; the clock starts now."""
        self._pending = (obs["turn"], time.perf_counter())
        if self.dead or not self._send(obs):
            self._pending = None

    def finish(self):
        """Collect the answer to the last begin(): (status, orders, elapsed_ms)."""
        if self._pending is None:
            self.stats["crashed"] += 1
            return "crashed", None, 0.0
        turn, t0 = self._pending
        self._pending = None

        def accept(o):
            if not isinstance(o, dict) or "turn" not in o:
                return False
            if o.get("turn") != turn:
                return None if (isinstance(o.get("turn"), int) and o["turn"] < turn) else False
            return isinstance(o.get("orders"), list)

        status, obj = self._wait(t0 + self.time_limit + self.bank, accept)
        used = time.perf_counter() - t0
        ms = used * 1000
        if status == "ok":
            self.bank = max(0.0, self.bank - max(0.0, used - self.time_limit))
        else:
            self.bank = 0.0
        self.stats[status] += 1
        if status == "ok":
            self.stats["max_ms"] = max(self.stats["max_ms"], ms)
            return status, obj["orders"], ms
        return status, None, ms

    @property
    def bank_ms(self):
        return int(self.bank * 1000)

    def query(self, obs):
        self.begin(obs)
        return self.finish()

    def end(self, final_msg):
        self._send(final_msg)

    def close(self):
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except Exception:
            pass
        try:
            self.proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except Exception:
                self.proc.kill()
            self.proc.wait()
        if self._err is not subprocess.DEVNULL:
            self._err.close()


class InProcessBot:
    """Wraps a Python object with .act(obs) -> orders. Used for fast self-play;
    the factory gets the init message. No time limit is enforced."""

    def __init__(self, factory, name="inproc", bank_ms=0):
        self.factory = factory
        self.bank_ms = bank_ms
        self.name = name
        self.policy = None
        self.stats = {"ok": 0, "timeout": 0, "malformed": 0, "crashed": 0, "max_ms": 0.0}

    def start(self, init_msg):
        self.policy = self.factory(init_msg)
        return "ok"

    def begin(self, obs):
        self._obs = obs

    def finish(self):
        return self.query(self._obs)

    def query(self, obs):
        t0 = time.perf_counter()
        orders = self.policy.act(obs)
        ms = (time.perf_counter() - t0) * 1000
        self.stats["ok"] += 1
        self.stats["max_ms"] = max(self.stats["max_ms"], ms)
        return "ok", orders, ms

    def end(self, final_msg):
        pass

    def close(self):
        pass
