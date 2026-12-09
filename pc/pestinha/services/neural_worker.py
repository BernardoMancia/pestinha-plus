from __future__ import annotations

import os
import threading


class NeuralWorker:
    def __init__(self, brain, name: str = "pestinha-brain", force_async: bool | None = None):
        self._brain = brain
        self._mail_lock = threading.Lock()
        self._wake = threading.Event()
        self._pending: tuple | None = None
        self._stop = False
        self._thread: threading.Thread | None = None
        self.steps_completed = 0
        self.dropped_jobs = 0
        if force_async is None:
            want_async = os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen"
        else:
            want_async = bool(force_async)
        self.active = want_async
        if want_async:
            self._thread = threading.Thread(target=self._run, name=name, daemon=True)
            self._thread.start()

    def set_brain(self, brain):
        with self._mail_lock:
            self._brain = brain
            self._pending = None

    def submit(
        self,
        intensities: dict,
        step_ms: int,
        reward: float = 0.0,
        dt: float = 0.1,
        learn_rate: float = 0.0,
    ):
        job = (dict(intensities), int(max(1, min(200, step_ms))), float(reward), float(dt), float(learn_rate))
        if not self.active:
            self._execute(self._brain, job)
            return
        with self._mail_lock:
            if self._pending is not None:
                self.dropped_jobs += 1
            self._pending = job
        self._wake.set()

    def sync_call(self, fn):
        brain = self._brain
        lock = getattr(brain, "_lock", None)
        if lock is not None:
            with lock:
                return fn()
        return fn()

    def stop(self, timeout: float = 1.5):
        self._stop = True
        self.active = False
        with self._mail_lock:
            self._pending = None
        self._wake.set()
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=max(0.1, float(timeout)))
        self._thread = None

    def _execute(self, brain, job: tuple):
        if brain is None:
            return
        intensities, step_ms, reward, dt, learn_rate = job
        lock = getattr(brain, "_lock", None)
        if lock is not None:
            with lock:
                brain.stimulate(intensities)
                brain.step(step_ms)
                if dt > 0.0:
                    brain.learn(reward, dt, learn_rate)
        else:
            brain.stimulate(intensities)
            brain.step(step_ms)
            if dt > 0.0:
                brain.learn(reward, dt, learn_rate)
        self.steps_completed += 1

    def _run(self):
        while not self._stop:
            self._wake.wait(timeout=0.5)
            self._wake.clear()
            while not self._stop:
                with self._mail_lock:
                    job = self._pending
                    brain = self._brain
                    self._pending = None
                if job is None:
                    break
                try:
                    self._execute(brain, job)
                except Exception:
                    pass
