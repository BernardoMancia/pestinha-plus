from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal


class FocusTimerService(QObject):
    ticked = Signal(int)
    completed = Signal()

    def __init__(self, app_ref):
        super().__init__(app_ref)
        self.app = app_ref
        self.remaining = 0
        self.running = False
        self.last_completed = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)

    @property
    def remaining_seconds(self) -> int:
        return max(0, int(self.remaining))

    def start(self, minutes: int):
        self.remaining = max(1, int(minutes)) * 60
        self.running = True
        self.last_completed = False
        self._timer.start(1000)
        self.ticked.emit(self.remaining)

    def stop(self):
        self.running = False
        self._timer.stop()
        self.ticked.emit(self.remaining)

    def toggle(self, minutes: int) -> bool:
        if self.running:
            self.stop()
            return False
        self.start(minutes)
        return True

    def label_text(self, default_minutes: int = 25) -> str:
        if self.running:
            m, s = divmod(max(0, self.remaining), 60)
            return f"Foco ativo: {m:02d}:{s:02d}"
        if self.last_completed:
            return "Sessão concluída! (+35 XP)"
        if self.remaining > 0:
            m, s = divmod(self.remaining, 60)
            return f"Foco pausado ({m:02d}:{s:02d})"
        return f"Pronto ({int(default_minutes):02d}:00)"

    def _on_tick(self):
        if not self.running:
            self._timer.stop()
            return
        self.remaining -= 1
        if self.remaining <= 0:
            self.remaining = 0
            self.running = False
            self.last_completed = True
            self._timer.stop()
            self.app.record_plus_event("focus_done", detail="Sessão de foco concluída")
            self.app.sound.play("achievement")
            self.app.pet.emit_particles("stars", 12)
            if hasattr(self.app, "say"):
                self.app.say("Sessão de foco concluída! (+35 XP)", icon="🎯", duration=5.0)
            self.completed.emit()
        else:
            self.ticked.emit(self.remaining)
