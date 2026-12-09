import numpy as np
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from ..world.arrastavel import FloatingWidget

from ..config import EMOTION_NAMES
from .rotulos import nome_canal
from ..core.protesto import STAGE_NAMES

BG = QColor("#0d110f")
PANEL = QColor("#141b16")
TEXT = QColor("#dcebe0")
MUTED = QColor("#7f9886")
GRID = QColor("#24332a")
INPUT = QColor("#4fb3ff")
EFFICACY = QColor("#ffb347")
MOTOR = QColor("#ffd84d")
GOOD = QColor("#5fe07a")

KIND_RGB = {0: (79, 179, 255), 1: (95, 224, 122), 2: (255, 140, 90), 3: (255, 216, 77)}

MOTOR_EFFECT = {
    "WANDER": "velocidade, passeios",
    "WATCH": "fixa o cursor",
    "CHEER": "pulinhos, giros",
    "STARTLE": "pulo de susto",
    "DROWSE": "lentidão, pálpebras",
    "ANGRY": "tremor",
    "SAD": "menos exploração",
    "SETTLE": "balanço",
}


class NeuralMonitor(FloatingWidget):
    def __init__(self, app, default_pos):
        super().__init__(app, "neural", f"{app.nome} · Monitor neural", (1180, 700), (980, 620), default_pos)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)

    def showEvent(self, event):
        super().showEvent(event)
        self.app.brain.recording = True
        if not self.timer.isActive():
            self.timer.start(150)

    def hideEvent(self, event):
        self.timer.stop()
        self.app.brain.recording = False
        self.app.brain.raster.clear()
        super().hideEvent(event)


    def paintEvent(self, _event):
        p = QPainter(self)
        p.fillRect(self.rect(), BG)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        split = int(w * 0.52)
        self._raster(p, QRectF(16, 16, split - 24, h - 32))
        self._panel(p, QRectF(split + 8, 16, w - split - 24, h - 32))
        p.end()

    def _title(self, p, x, y, text):
        p.setPen(MUTED)
        p.setFont(QFont("Consolas", 8, QFont.Bold))
        p.drawText(int(x), int(y), text.upper())

    def _raster(self, p, area):
        brain = self.app.brain
        self._title(p, area.left(), area.top() + 10, "Disparos · últimos 3 s · 1 coluna = 10 ms")
        label_w = 92
        box = QRectF(area.left() + label_w, area.top() + 20, area.width() - label_w, area.height() - 40)
        p.fillRect(box, PANEL)

        bins = brain.raster_snapshot() if hasattr(brain, "raster_snapshot") else list(brain.raster)
        if bins:
            fired = np.stack(bins, axis=1)
            T = fired.shape[1]
            target_rows = min(brain.N, max(180, int(box.height())))
            if brain.N > target_rows:
                idx_bins = np.linspace(0, brain.N, target_rows + 1, dtype=np.int32)
                ds_fired = np.zeros((target_rows, T), dtype=bool)
                ds_kind = np.zeros(target_rows, dtype=np.int32)
                for r_i in range(target_rows):
                    s0, e0 = int(idx_bins[r_i]), int(idx_bins[r_i + 1])
                    if e0 > s0:
                        ds_fired[r_i] = fired[s0:e0].any(axis=0)
                        ds_kind[r_i] = int(brain.kind[s0])
                disp_h = target_rows
                disp_fired = ds_fired
                disp_kind = ds_kind
            else:
                disp_h = brain.N
                disp_fired = fired
                disp_kind = brain.kind
            rgb = np.zeros((disp_h, T, 3), dtype=np.uint8)
            rgb[:] = (20, 27, 22)
            for kind, color in KIND_RGB.items():
                rows = disp_kind == kind
                if rows.any():
                    rgb[rows] = np.where(disp_fired[rows][..., None], np.array(color, dtype=np.uint8), rgb[rows])
            data = np.ascontiguousarray(rgb)
            img = QImage(data.data, T, disp_h, 3 * T, QImage.Format_RGB888)
            width = box.width() * T / brain.raster.maxlen
            target = QRectF(box.right() - width, box.top(), width, box.height())
            p.drawImage(target, img)

        p.setFont(QFont("Consolas", 7))
        row_h = box.height() / brain.N
        for pool in brain.pools:
            y0 = box.top() + pool["start"] * row_h
            y1 = y0 + pool["n"] * row_h
            p.setPen(GRID)
            p.drawLine(int(box.left()), int(y0), int(box.right()), int(y0))
            if pool["n"] * row_h >= 7:
                color = {"sensory": INPUT, "motor": MOTOR}.get(pool["group"], TEXT)
                p.setPen(color)
                p.drawText(QRectF(area.left(), y0, label_w - 6, y1 - y0), Qt.AlignRight | Qt.AlignVCenter, nome_canal(pool["name"]))
        p.setPen(MUTED)
        p.drawText(QRectF(box.left(), box.bottom() + 4, box.width(), 14), Qt.AlignLeft, "−3 s")
        p.drawText(QRectF(box.left(), box.bottom() + 4, box.width(), 14), Qt.AlignRight, "agora")

    def _bar(self, p, x, y, w, value, color, h=6):
        p.fillRect(QRectF(x, y, w, h), GRID)
        p.fillRect(QRectF(x, y, w * max(0.0, min(1.0, value)), h), color)

    def _panel(self, p, area):
        app = self.app
        brain = app.brain
        x, y, w = area.left(), area.top(), area.width()
        mono = QFont("Consolas", 8)

        self._title(p, x, y + 10, f"{brain.describe()}")
        y += 20
        eff = brain.efficacy()
        all_names = list(brain.sensory_names)
        ranked_names = sorted(
            all_names,
            key=lambda n: (-float(app.intensities.get(n, 0.0)), all_names.index(n)),
        )
        names = ranked_names[:24]
        col_w = (w - 16) / 3
        row_step = 15
        for i, name in enumerate(names):
            cx = x + (i % 3) * (col_w + 8)
            cy = y + (i // 3) * row_step
            p.setFont(QFont("Consolas", 7))
            p.setPen(TEXT)
            p.drawText(QRectF(cx, cy, 58, 12), Qt.AlignLeft | Qt.AlignVCenter, nome_canal(name)[:10])
            bx = cx + 60
            bw = max(24.0, col_w - 60 - 28)
            self._bar(p, bx, cy + 1, bw, app.intensities.get(name, 0.0), INPUT, 4)
            self._bar(p, bx, cy + 7, bw, eff[name], EFFICACY, 3)
            p.setPen(MUTED)
            p.drawText(QRectF(bx + bw + 2, cy, 26, 12), Qt.AlignRight | Qt.AlignVCenter, f"{eff[name]:.2f}")
        y += ((len(names) + 2) // 3) * row_step + 8

        bs = brain.brain_stats() if hasattr(brain, "brain_stats") else {}
        iq_txt = f" · QI {app.cognitive.iq_score()} ({app.cognitive.cognitive_stage()})" if hasattr(app, "cognitive") else ""
        p.setFont(QFont("Consolas", 7))
        p.setPen(GOOD)
        p.drawText(
            QRectF(x, y, w, 14),
            Qt.AlignLeft,
            f"DA {bs.get('dopamine_hz', 0):.1f} · 5HT {bs.get('serotonin_hz', 0):.1f} · NE {bs.get('noradren_hz', 0):.1f} · "
            f"ACh {bs.get('acetylcholine_hz', 0):.1f} · OXY {bs.get('oxytocin_hz', 0):.1f} Hz{iq_txt}",
        )
        y += 14
        p.setPen(INPUT)
        p.drawText(
            QRectF(x, y, w, 14),
            Qt.AlignLeft,
            f"END {bs.get('endorphin_hz', 0):.1f} · CORT {bs.get('cortisol_hz', 0):.1f} · MEL {bs.get('melatonin_hz', 0):.1f} · "
            f"GABA {bs.get('gaba_hz', 0):.1f} · GLU {bs.get('glutamate_hz', 0):.1f} Hz · CSR {bs.get('csr_ram_mb', 0):.1f} MB",
        )
        y += 18

        self._title(p, x, y + 10, "Motores → o que controlam no corpo")
        y += 20
        motor = brain.motor_activity()
        tone = app.behavior.tone
        for m in tone.r:
            p.setFont(mono)
            p.setPen(MOTOR)
            p.drawText(QRectF(x, y, 62, 14), Qt.AlignLeft | Qt.AlignVCenter, nome_canal(m))
            self._bar(p, x + 64, y + 4, w * 0.36, tone.r[m], MOTOR)
            p.setPen(TEXT)
            p.drawText(QRectF(x + 70 + w * 0.36, y, 60, 14), Qt.AlignLeft | Qt.AlignVCenter, f"{motor[m]:5.1f} Hz")
            p.setPen(MUTED)
            p.drawText(QRectF(x + 130 + w * 0.36, y, w, 14), Qt.AlignLeft | Qt.AlignVCenter, MOTOR_EFFECT[m])
            y += 17
        y += 4
        p.setPen(TEXT)
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"velocidade {tone.speed():3.0f} px/s · pulinho {tone.hop_chance():.0%} · "
                   f"altura {tone.hop_power():3.0f} · tremor {tone.shake():.1f} px")
        y += 15
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"balanço {tone.sway():.1f}° · pálpebra +{tone.lid_droop():.2f} · "
                   f"fixa cursor {tone.watch():.0%} · sobe janela {tone.climb_chance():.0%}")
        y += 26

        self._title(p, x, y, "Estado")
        y += 10
        emo = app.emotion
        p.setFont(QFont("Consolas", 11, QFont.Bold))
        p.setPen(GOOD)
        p.drawText(QRectF(x, y, w, 18), Qt.AlignLeft, EMOTION_NAMES.get(app.pet_state.emotion, app.pet_state.emotion))
        p.setFont(mono)
        p.setPen(TEXT)
        p.drawText(QRectF(x + 140, y + 3, w, 16), Qt.AlignLeft,
                   f"valência {emo.valence:+.2f} · ativação {emo.arousal:+.2f}")
        y += 24
        d = app.drives
        for label, value in (("energia", d.energy), ("estimulação", d.stimulation), ("carência", d.contact)):
            p.setPen(TEXT)
            p.drawText(QRectF(x, y, 90, 12), Qt.AlignLeft | Qt.AlignVCenter, label)
            self._bar(p, x + 92, y + 3, w * 0.4, value, GOOD)
            p.drawText(QRectF(x + 98 + w * 0.4, y, 50, 12), Qt.AlignLeft | Qt.AlignVCenter, f"{value:.2f}")
            y += 16
        y += 6
        pr = app.protest
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"insatisfação {pr.grievance:.2f} · protesto: {STAGE_NAMES[pr.stage]} · revoluções {pr.revolutions}")
        y += 16
        poke = app.last_poke_response
        poke_text = "—" if poke is None else f"{poke:.2f}"
        p.drawText(QRectF(x, y, w, 14), Qt.AlignLeft,
                   f"última cutucada: resposta {poke_text} · eficácia da cutucada {eff['POKE']:.2f}"
                   + ("   · DORMINDO" if app.asleep else ""))
