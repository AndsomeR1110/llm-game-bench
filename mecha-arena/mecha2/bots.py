"""选手程序的外壳：每个选手是一个子进程，标准输入收 JSON，标准输出回 JSON，一行一条。
也可以把同进程里的 Python 对象包起来用（自测更快，不限时）。

限时：每条要回答的消息给 time_ms，超出部分从整场共用的 bank_ms 里扣，两样都用完才算超时。
超时、崩溃、格式不对都不判负：这一次沿用上一条指令。连续 100 次超时当作掉线，不再问它。"""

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

    def __init__(self, cmd, name=None, cwd=None, stderr_path=None, time_ms=50, max_line_bytes=1_000_000, bank_ms=10000):
        self.name = name or cmd
        self.cmd = cmd
        self.time_limit = time_ms / 1000.0
        self.bank = bank_ms / 1000.0
        self.max_line = max_line_bytes
        self._err = open(stderr_path, "wb") if stderr_path else subprocess.DEVNULL
        args = list(cmd) if not isinstance(cmd, str) else cmd if os.name == "nt" else shlex.split(cmd)      # Windows 直接收整条命令，免得反斜杠被吃掉
        self.proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._err,
            cwd=cwd, start_new_session=True, bufsize=-1)
        self._q = queue.Queue()          # (arrival_time, line)
        self._held = collections.deque()  # lines read but not yet used (arrived after a deadline)
        self.dead = False
        self.silent = 0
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

    def _wait(self, deadline, accept, soft=None):
        """读到一条合格的回答或到点为止。收到坏行以后只再等到 soft（不动用备用时间）。"""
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
                if soft: deadline = min(deadline, soft)
                continue
            if ok is None:          # stale answer to an earlier turn: ignore
                continue
            if ok:
                return "ok", obj
            malformed += 1
            if soft: deadline = min(deadline, soft)

    def ask(self, msg, accept, limit=None):
        """发一条消息并等回答。返回 (状态, 回答)。limit 不给就用每次限时加备用时间。"""
        t0 = time.perf_counter()
        if self.dead or not self._send(msg):
            self.stats["crashed"] += 1
            return "crashed", None
        dl = t0 + (limit if limit is not None else self.time_limit + self.bank)
        status, obj = self._wait(dl, accept, t0 + (self.time_limit if limit is None else limit))
        used = time.perf_counter() - t0
        if limit is None:
            self.bank = max(0.0, self.bank - max(0.0, used - self.time_limit)) if status == "ok" else 0.0 if status == "timeout" else self.bank
        self.stats[status] += 1
        self.silent = self.silent + 1 if status == "timeout" else 0
        if self.silent >= 100: self.dead = True          # 连续 100 次超时当作掉线
        if status == "ok": self.stats["max_ms"] = max(self.stats["max_ms"], used * 1000)
        return status, obj if status == "ok" else None

    def tell(self, msg):
        self._send(msg)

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


class LocalBot:
    """同进程选手：obj.build(init) 返回配装，obj.act(状态) 返回指令，
    可选 obj.start(消息)（每局开始）、obj.rebuild(消息)（局间换零件，返回新配装）。"""

    def __init__(self, obj, name="local"):
        self.obj, self.name = obj, name
        self.stats = {"ok": 0, "timeout": 0, "malformed": 0, "crashed": 0, "max_ms": 0.0}

    def ask(self, msg, accept, limit=None):
        k = msg["type"]; o = self.obj; self.stats["ok"] += 1
        if k == "tick": return "ok", o.act(msg)
        if k == "init": return "ok", dict(type="ready", build=o.build(msg))
        f = getattr(o, "rebuild", None)
        return "ok", dict(type="build", build=f(msg) if f else msg["my_build"])

    def tell(self, msg):
        f = getattr(self.obj, "start", None)
        if msg["type"] == "round" and f: f(msg)

    def close(self): pass
