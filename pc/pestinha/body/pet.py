import math
import random
import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ..config import EMOTION_NAMES
from ..core.emotion import EYE_SHAPES
from ..core.physics import Body
from .. import plataforma
from ..ajustes import (
    LADO_JANELA_PET as WIN,
    TEMPO_MAX_CUTUCADA_MS as POKE_MAX_MS,
    DISTANCIA_INICIO_ARRASTE as DRAG_START_PX,
    VELOCIDADE_ARREMESSO as THROW_MIN_SPEED,
    JANELA_CARINHO as RUB_WINDOW,
    TROCAS_CARINHO as RUB_REVERSALS,
    DESLOCAMENTO_CARINHO as RUB_MIN_TRAVEL,
)

from .desenho_rosto import BODY_H, BODY_W, PADRAO, draw_face, draw_zzz, lerp_shape

CX, CY = WIN / 2, WIN / 2 - 6


def set_no_activate(widget):
    try:
        plataforma.sem_foco_nativo(int(widget.winId()))
    except Exception:
        pass


def overlay_flags():
    return (
        Qt.FramelessWindowHint
        | Qt.Tool
        | Qt.WindowStaysOnTopHint
        | Qt.WindowDoesNotAcceptFocus
    )


class PetWindow(QWidget):

    poked = Signal()
    drag_started = Signal()
    drag_ended = Signal()
    thrown = Signal(float)
    menu_requested = Signal(object)

    def __init__(self, x, y, state):
        super().__init__(None, overlay_flags())
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(WIN, WIN)

        self.body = Body(x, y, BODY_W / 2, BODY_H / 2)
        self.state = state
        self.aparencia = PADRAO
        self.pet_id = "bryan"
        self.hd_art_enabled = True
        self.art_dir = None
        self.next_blink = time.monotonic() + random.uniform(2.0, 5.0)

        self._press = None
        self._grab = (0.0, 0.0)
        self._dragging = False
        self._samples = []
        self._held_angle = 0.0
        self._rub = []
        self._particles = []
        self._portal_until = 0.0
        self._portal_duration = 1.2
        self._portal_mode = "out"
        self._dance_until = 0.0
        self._ninja_until = 0.0
        self._drama_until = 0.0
        self._cursor_chase_until = 0.0
        self._anim_name = ""
        self._anim_started = 0.0
        self._anim_until = 0.0
        self._anim_dir = 1.0
        self._double_blink_at = 0.0
        self._next_saccade = time.monotonic() + 1.5
        self._saccade = (0.0, 0.0)
        self._squash_x = 1.0
        self._squash_y = 1.0
        self._was_grounded = False
        self._last_anim_t = time.monotonic()
        self._last_dance_note_t = 0.0
        self._last_pos = None
        self._font_sym_11 = QFont("Segoe UI Symbol", 11, QFont.Bold)
        self._font_sym_12 = QFont("Segoe UI Symbol", 12, QFont.Bold)
        self._font_label = QFont("Consolas", 9, QFont.Bold)
        self._font_badge = QFont("Segoe UI", 13, QFont.Bold)
        self.day_night_enabled = False
        self.audio_dance_enabled = True
        self._audio_level = 0.0
        self._audio_beat = 0.0
        self._audio_groove = 0.0
        self.jetpack_thrust = 0.0
        self.weather_fx = ""
        self.weather_fx_enabled = True
        self.has_umbrella = False
        self.has_scarf = False
        self.star_fx_enabled = False
        self.setMouseTracking(True)

    def set_audio_level(self, level: float, beat: float = 0.0, groove: float = 0.0):
        self._audio_level = max(0.0, min(1.0, float(level)))
        self._audio_beat = max(0.0, min(1.0, float(beat)))
        self._audio_groove = max(0.0, min(1.0, float(groove)))

    def start_dance(self, duration=5.5):
        self._dance_until = time.monotonic() + max(1.0, float(duration))
        self.emit_particles("stars", 12)

    def start_ninja(self, duration=4.5):
        self._ninja_until = time.monotonic() + max(1.0, float(duration))
        self.emit_particles("smoke", 12)

    def start_drama(self, duration=6.0):
        self._drama_until = time.monotonic() + max(1.5, float(duration))
        self.emit_particles("sparks", 8)

    def start_cursor_chase(self, duration=7.0):
        self._cursor_chase_until = time.monotonic() + max(1.5, float(duration))
        self.emit_particles("stars", 8)

    def is_cursor_chasing(self, now=None):
        t = time.monotonic() if now is None else now
        return t < self._cursor_chase_until

    def clear_drama(self):
        self._drama_until = 0.0

    def trigger_anim(self, name: str, duration: float = 1.8):
        now = time.monotonic()
        dur = max(0.5, float(duration))
        self._anim_name = str(name or "")
        self._anim_started = now
        self._anim_until = now + dur
        self._anim_dir = random.choice((-1.0, 1.0))
        if name == "celebrate":
            self.emit_particles("confetti", 14)
            self.emit_particles("stars", 6)
            if self.body.grounded:
                self.body.jump(0.0, -340.0)
        elif name == "joy_bounce":
            self.emit_particles("hearts", 8)
            self.emit_particles("stars", 4)
        elif name == "wave_hello":
            self.emit_particles("stars", 6)
        elif name == "wiggle_excite":
            self.emit_particles("sparks", 6)
        elif name == "purr_glow":
            self.emit_particles("hearts", 7)

    def active_anim(self, now=None) -> str:
        t = time.monotonic() if now is None else now
        if self._anim_name and t < self._anim_until:
            return self._anim_name
        return ""

    def emit_particles(self, kind="hearts", count=6):
        palette = {
            "hearts": QColor("#ff6b9d"),
            "sparks": QColor("#ff7043"),
            "stars": QColor("#ffd54f"),
            "portal": QColor("#00e5ff"),
            "smoke": QColor("#b0bec5"),
            "notes": QColor("#ea80fc"),
            "flame": QColor("#ff9800"),
            "confetti": QColor("#ffd54f"),
        }
        confetti_cols = ("#ff5252", "#ffd740", "#69f0ae", "#40c4ff", "#e040fb", "#ffab40")
        base_col = palette.get(kind, self.aparencia.olho)
        for idx in range(max(1, int(count))):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(22.0, 68.0) if kind != "confetti" else random.uniform(45.0, 110.0)
            col = QColor(confetti_cols[idx % len(confetti_cols)]) if kind == "confetti" else base_col
            self._particles.append([
                CX + random.uniform(-24.0, 24.0),
                CY + random.uniform(-24.0, 10.0),
                math.cos(ang) * spd * 0.65,
                -abs(math.sin(ang) * spd) - (36.0 if kind == "confetti" else 24.0),
                0.0,
                random.uniform(0.7, 1.3),
                kind,
                col,
            ])
        if len(self._particles) > 48:
            self._particles = self._particles[-48:]

    def emit_jetpack_exhaust(self, thrust: float):
        t = max(0.0, min(1.0, float(thrust)))
        if t <= 0.08:
            return
        ang = math.radians(self.body.angle)
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        for side in (-1, 1):
            lx, ly = side * 62.0, 38.0
            rx = CX + lx * cos_a - ly * sin_a
            ry = CY + lx * sin_a + ly * cos_a
            kind = "flame" if random.random() < 0.68 else "smoke"
            col = QColor("#ffab40") if kind == "flame" else QColor("#cfd8dc")
            self._particles.append([
                rx + random.uniform(-4.0, 4.0),
                ry + random.uniform(-2.0, 4.0),
                random.uniform(-22.0, 22.0) - self.body.vx * 0.08,
                random.uniform(55.0, 125.0) * (0.6 + 0.5 * t),
                0.0,
                random.uniform(0.22, 0.48),
                kind,
                col,
            ])
        if len(self._particles) > 48:
            self._particles = self._particles[-48:]

    def start_portal(self, mode="out", duration=1.2):
        self._portal_mode = mode
        self._portal_duration = max(0.3, float(duration))
        self._portal_until = time.monotonic() + self._portal_duration
        self.emit_particles("portal", 14)

    def _track_rub(self, x):
        now = time.monotonic()
        self._rub.append((now, x))
        self._rub = [r for r in self._rub if now - r[0] < RUB_WINDOW]
        reversals, travel, last_dir = 0, 0.0, 0
        for (_, x0), (_, x1) in zip(self._rub, self._rub[1:]):
            step = x1 - x0
            if abs(step) < 2:
                continue
            direction = 1 if step > 0 else -1
            if last_dir and direction != last_dir:
                reversals += 1
            last_dir = direction
            travel += abs(step)
        if reversals >= RUB_REVERSALS and travel >= RUB_MIN_TRAVEL:
            self.state.mark_caress(now)

    def showEvent(self, event):
        super().showEvent(event)
        set_no_activate(self)


    def animate(self, now):
        dt = max(0.004, min(0.10, now - self._last_anim_t))
        self._last_anim_t = now
        st = self.state
        target = dict(EYE_SHAPES.get(st.emotion, EYE_SHAPES["observando"]))
        if st.emotion != "dormindo":
            droop = st.tone.lid_droop()
            if self._anim_name == "nod_off" and now < self._anim_until:
                droop = max(droop, 0.45)
            target["inner"] = min(0.8, target["inner"] + droop)
            target["outer"] = min(0.8, target["outer"] + droop)
        st.shape = lerp_shape(st.shape, target, min(1.0, 0.22 * (dt / 0.016)))

        if self._double_blink_at > 0.0 and now >= self._double_blink_at:
            st.blink_until = now + 0.11
            self._double_blink_at = 0.0
        elif now >= self.next_blink:
            st.blink_until = now + 0.13
            if random.random() < 0.18:
                self._double_blink_at = now + 0.22
            self.next_blink = now + random.uniform(2.5, 6.0)

        if now >= self._next_saccade:
            self._next_saccade = now + random.uniform(0.9, 2.6)
            self._saccade = (random.uniform(-0.18, 0.18), random.uniform(-0.12, 0.12))

        grounded = bool(self.body.grounded)
        if grounded and not self._was_grounded:
            self._squash_x = 1.16
            self._squash_y = 0.86
        elif not grounded and self._was_grounded and self.body.vy < -120.0:
            self._squash_x = 0.88
            self._squash_y = 1.14
        self._was_grounded = grounded
        relax = min(1.0, dt * 11.0)
        self._squash_x += (1.0 - self._squash_x) * relax
        self._squash_y += (1.0 - self._squash_y) * relax

        if self.body.held:
            vx = self._velocity()[0]
            sway = max(-35.0, min(35.0, -vx * 0.03))
            self.body.angle += (self._held_angle + sway - self.body.angle) * 0.25

        if now < self._dance_until and (now - self._last_dance_note_t) >= 0.28:
            self._last_dance_note_t = now
            self.emit_particles("notes", 1)

        if self._particles:
            alive = []
            for pt in self._particles:
                pt[0] += pt[2] * dt
                pt[1] += pt[3] * dt
                if pt[6] == "confetti":
                    pt[3] += 160.0 * dt
                pt[4] += dt
                if pt[4] < pt[5]:
                    alive.append(pt)
            self._particles = alive

        nx, ny = int(self.body.x - CX), int(self.body.y - CY)
        if self._last_pos != (nx, ny):
            self._last_pos = (nx, ny)
            self.move(nx, ny)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        st = self.state
        if st.desk_top is not None:
            corte = int(st.desk_top - self.y())
            p.setClipRect(QRect(0, 0, self.width(), max(0, min(self.height(), corte))))
        shake = st.shake
        jitter_x = random.uniform(-shake, shake) if shake else 0.0
        jitter_y = random.uniform(-shake, shake) if shake else 0.0

        now_t = time.monotonic()
        sway = 0.0
        scale_x = self._squash_x
        scale_y = self._squash_y
        if st.emotion == "dormindo":
            breath = math.sin(now_t * 1.5)
            jitter_y += 1.5 * breath
            scale_x *= 1.0 - 0.030 * breath
            scale_y *= 1.0 + 0.035 * breath
        else:
            breath = math.sin(now_t * 2.4)
            scale_x *= 1.0 - 0.020 * breath
            scale_y *= 1.0 + 0.022 * breath
            if self.body.grounded:
                sway = st.tone.sway() * math.sin(now_t * 2.2)
                if abs(self.body.vx) > 25.0 and not st.at_desk and not st.castigo:
                    speed_f = min(1.0, abs(self.body.vx) / 220.0)
                    jitter_y -= abs(math.sin(now_t * 12.0)) * 4.5 * speed_f
                    sway += max(-4.5, min(4.5, self.body.vx * 0.015))

        dancing = now_t < self._dance_until
        ninja = now_t < self._ninja_until
        dramatic = now_t < self._drama_until
        anim = self._anim_name if (self._anim_name and now_t < self._anim_until) else ""
        anim_prog = 0.0
        if anim:
            dur = max(0.2, self._anim_until - self._anim_started)
            anim_prog = max(0.0, min(1.0, (now_t - self._anim_started) / dur))

        wink_side = 0
        blush = 0.85 if st.feliz_fechado() else (0.45 if st.emotion == "feliz" else 0.0)
        star_eyes = False
        purr_glow = 0.0
        yawn = 0.0
        badge_glyph = ""

        if dancing:
            jitter_y += -abs(math.sin(now_t * 11.0)) * 12.0
            sway += math.sin(now_t * 11.0) * 14.0
        elif dramatic:
            sway = 180.0 - self.body.angle
        elif ninja:
            phase = self._ninja_until - now_t
            if 2.6 < phase < 3.8:
                p.setOpacity(0.18)
            else:
                jitter_x += math.sin(now_t * 9.0) * 8.0
        elif anim == "stretch_yawn":
            bell = math.sin(anim_prog * math.pi)
            scale_x *= 1.0 - 0.10 * bell
            scale_y *= 1.0 + 0.14 * bell
            jitter_y -= 4.0 * bell
            yawn = bell
        elif anim == "wave_hello":
            bell = math.sin(anim_prog * math.pi)
            sway += math.sin(anim_prog * math.tau * 3.0) * 10.0 * bell
            jitter_y -= abs(math.sin(anim_prog * math.tau * 2.0)) * 5.0 * bell
            if 0.25 < anim_prog < 0.72:
                wink_side = 1
            blush = max(blush, 0.55 * bell)
        elif anim == "wiggle_excite":
            bell = math.sin(anim_prog * math.pi)
            w = math.sin(anim_prog * math.tau * 5.0)
            scale_x *= 1.0 + 0.08 * w * bell
            scale_y *= 1.0 - 0.08 * w * bell
            sway += w * 7.0 * bell
            star_eyes = True
        elif anim == "celebrate":
            sway += anim_prog * 360.0 * self._anim_dir
            jitter_y -= math.sin(anim_prog * math.pi) * 24.0
            star_eyes = True
            blush = 0.75
        elif anim == "curious_tilt":
            bell = math.sin(anim_prog * math.pi)
            sway += 12.0 * self._anim_dir * bell
            badge_glyph = "?"
        elif anim == "joy_bounce":
            hop = abs(math.sin(anim_prog * math.tau * 1.5))
            jitter_y -= hop * 16.0
            scale_x *= 1.0 - 0.07 * hop
            scale_y *= 1.0 + 0.09 * hop
            star_eyes = True
            blush = 0.75
        elif anim == "nod_off":
            nod = math.sin(anim_prog * math.tau * 2.0)
            sway += nod * 6.0
            jitter_y += max(0.0, nod) * 5.0
        elif anim == "purr_glow":
            bell = math.sin(anim_prog * math.pi)
            purr_glow = 0.5 + 0.5 * math.sin(now_t * 7.0) * bell
            blush = max(blush, 0.95 * bell)
        elif (
            self.audio_dance_enabled
            and self.body.grounded
            and st.emotion != "dormindo"
            and not st.castigo
            and (self._audio_groove > 0.12 or self._audio_beat > 0.15)
        ):
            bob = self._audio_beat * 7.5 + self._audio_groove * abs(math.sin(now_t * 8.0)) * 3.5
            jitter_y -= bob
            sway += math.sin(now_t * 6.5) * (self._audio_groove * 5.5 + self._audio_beat * 4.0)

        if st.emotion == "assustado" and not badge_glyph:
            badge_glyph = "!"
        elif st.feliz_fechado() and purr_glow <= 0.02:
            purr_glow = 0.35 + 0.25 * math.sin(now_t * 5.5)

        portal_scale = 1.0
        portal_spin = 0.0
        if now_t < self._portal_until:
            frac = max(0.0, min(1.0, (self._portal_until - now_t) / self._portal_duration))
            progress = 1.0 - frac
            portal_scale = max(0.08, 1.0 - progress) if self._portal_mode == "out" else max(0.08, progress)
            portal_spin = progress * 540.0
            p.save()
            p.translate(CX, CY)
            for ring in range(3):
                rad = 36 + ring * 18 + 6 * math.sin(now_t * 10 + ring)
                col = QColor("#00e5ff" if ring % 2 == 0 else "#b388ff")
                col.setAlpha(int(190 * frac))
                p.setPen(QPen(col, 3.0))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(0, 0), rad, rad * 0.78)
            p.restore()

        p.save()
        p.translate(CX + jitter_x, CY + jitter_y)
        p.rotate(self.body.angle + sway + portal_spin)
        p.scale(portal_scale * scale_x, portal_scale * scale_y)
        blink = 0.08 if now_t < st.blink_until else 1.0
        face_emotion = "drama_morto" if dramatic else ("feliz" if dancing else st.emotion)
        gx, gy = st.gaze
        gaze_eff = (
            max(-1.0, min(1.0, gx + self._saccade[0])),
            max(-1.0, min(1.0, gy + self._saccade[1])),
        )
        draw_face(
            p,
            st.shape,
            gaze_eff,
            blink,
            face_emotion,
            carinho=((st.feliz_fechado() or anim in ("stretch_yawn", "purr_glow")) and not dramatic),
            aparencia=self.aparencia,
            pet_id=self.pet_id,
            hd_art=self.hd_art_enabled,
            art_dir=self.art_dir,
            jetpack_thrust=self.jetpack_thrust,
            jetpack_phase=now_t,
            wink_side=wink_side,
            blush=blush,
            star_eyes=star_eyes,
            purr_glow=purr_glow,
            yawn=yawn,
        )
        if self.day_night_enabled:
            hour = time.localtime().tm_hour
            if hour >= 20 or hour < 6:
                tint = QColor(30, 52, 110, 32)
                p.setPen(Qt.NoPen)
                p.setBrush(tint)
                p.drawRoundedRect(QRectF(-BODY_W / 2, -BODY_H / 2, BODY_W, BODY_H), 20, 20)
        p.restore()

        if badge_glyph:
            p.save()
            by = CY - 54.0 + math.sin(now_t * 6.0) * 3.0
            p.setPen(QColor("#ffd54f" if badge_glyph == "?" else "#ff5252"))
            p.setFont(self._font_badge)
            p.drawText(QRectF(CX + 26.0, by - 14.0, 28.0, 28.0), Qt.AlignCenter, badge_glyph)
            p.restore()

        if self._particles:
            for x, y, _vx, _vy, age, life, kind, col in self._particles:
                alpha = int(255 * max(0.0, 1.0 - age / life))
                c = QColor(col)
                c.setAlpha(alpha)
                p.setPen(c)
                p.setBrush(c)
                if kind == "hearts":
                    p.setFont(self._font_sym_11)
                    p.drawText(QRectF(x - 10, y - 10, 20, 20), Qt.AlignCenter, "♥")
                elif kind == "stars":
                    p.setFont(self._font_sym_11)
                    p.drawText(QRectF(x - 10, y - 10, 20, 20), Qt.AlignCenter, "★")
                elif kind == "notes":
                    p.setFont(self._font_sym_12)
                    p.drawText(QRectF(x - 10, y - 10, 20, 20), Qt.AlignCenter, "♪")
                elif kind == "confetti":
                    p.drawRect(QRectF(x - 3.5, y - 2.2, 7.0, 4.4))
                elif kind == "smoke":
                    p.drawEllipse(QPointF(x, y), 6.5, 6.5)
                elif kind == "flame":
                    p.drawEllipse(QPointF(x, y), 4.6, 4.6)
                else:
                    p.drawEllipse(QPointF(x, y), 3.2, 3.2)

        if self.weather_fx_enabled and self.weather_fx:
            self._paint_weather_fx(p, now_t)

        if st.emotion == "dormindo":
            draw_zzz(p, CX + jitter_x, CY + jitter_y, now_t, self.aparencia.olho)

        if st.show_label:
            p.setPen(self.aparencia.olho)
            p.setFont(self._font_label)
            p.drawText(QRectF(0, WIN - 22, WIN, 20), Qt.AlignCenter, EMOTION_NAMES.get(st.emotion, st.emotion))
        p.end()

    def _paint_weather_fx(self, p: QPainter, now_t: float):
        kind = self.weather_fx
        p.save()
        if kind in ("rain", "storm"):
            col = QColor("#4fc3f7" if kind == "rain" else "#90caf9")
            col.setAlpha(195)
            p.setPen(QPen(col, 2.0, Qt.SolidLine, Qt.RoundCap))
            for i in range(9):
                rx = 18.0 + ((i * 27.0 + now_t * 36.0) % (WIN - 36.0))
                ry = ((i * 31.0 + now_t * 170.0) % (WIN - 28.0))
                p.drawLine(QPointF(rx, ry), QPointF(rx - 4.5, ry + 11.0))
            if self.has_umbrella:
                p.setPen(QPen(QColor("#eceff1"), 2.0))
                p.drawLine(QPointF(CX, CY - 58.0), QPointF(CX, CY - 28.0))
                p.setBrush(QColor("#29b6f6" if kind == "rain" else "#7e57c2"))
                p.setPen(QPen(QColor("#e1f5fe"), 1.6))
                p.drawPie(QRectF(CX - 46.0, CY - 78.0, 92.0, 48.0), 0, 180 * 16)
        elif kind == "hot":
            sun_c = QPointF(WIN - 28.0, 26.0)
            p.setBrush(QColor(255, 213, 79, 220))
            p.setPen(QPen(QColor(255, 179, 0, 230), 2.0))
            p.drawEllipse(sun_c, 9.5, 9.5)
            for k in range(8):
                ang = now_t * 0.9 + k * (math.tau / 8.0)
                p.drawLine(
                    QPointF(sun_c.x() + math.cos(ang) * 12.5, sun_c.y() + math.sin(ang) * 12.5),
                    QPointF(sun_c.x() + math.cos(ang) * 17.5, sun_c.y() + math.sin(ang) * 17.5),
                )
        elif kind == "cold":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(225, 245, 254, 215))
            for i in range(8):
                sx = 18.0 + ((i * 29.0 + math.sin(now_t * 1.5 + i) * 14.0) % (WIN - 36.0))
                sy = ((i * 33.0 + now_t * 42.0) % (WIN - 24.0))
                p.drawEllipse(QPointF(sx, sy), 3.0, 3.0)
            if self.has_scarf:
                p.setBrush(QColor("#ef5350"))
                p.setPen(QPen(QColor("#ffcdd2"), 1.4))
                p.drawRoundedRect(QRectF(CX - 34.0, CY + 24.0, 68.0, 12.0), 5.0, 5.0)
                p.drawRoundedRect(QRectF(CX + 14.0, CY + 31.0, 12.0, 18.0), 4.0, 4.0)
        elif kind == "night":
            p.setPen(QPen(QColor(255, 241, 118, 210), 1.6))
            p.setFont(QFont("Segoe UI Symbol", 11, QFont.Bold))
            p.drawText(QRectF(WIN - 44, 10, 34, 24), Qt.AlignCenter, "✦")
        p.restore()


    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.globalPosition()
        self.state.pressing = math.hypot(pos.x() - self.body.x, pos.y() - self.body.y) < 90
        self._press = (pos, time.monotonic())
        self._grab = (pos.x() - self.body.x, pos.y() - self.body.y)
        self._samples = [(time.monotonic(), pos.x(), pos.y())]

    def mouseMoveEvent(self, event):
        pos = event.globalPosition()
        if self._press is None:
            self._track_rub(pos.x())
            return
        if not self.state.allow_drag:
            return
        start = self._press[0]
        if not self._dragging:
            if math.hypot(pos.x() - start.x(), pos.y() - start.y()) < DRAG_START_PX:
                return
            self._dragging = True
            self._held_angle = self.body.angle
            self.body.held = True
            self.body.grounded = False
            self.body.platform = None
            self.drag_started.emit()

        self.body.x = pos.x() - self._grab[0]
        self.body.y = pos.y() - self._grab[1]
        now = time.monotonic()
        self._samples.append((now, pos.x(), pos.y()))
        self._samples = [s for s in self._samples if now - s[0] < 0.12]

    def cancel_interaction(self):
        self._press = None
        self._samples = []
        self.state.pressing = False
        if self._dragging:
            self._dragging = False
            self.body.held = False
            self.body.vx = self.body.vy = 0.0
            self.body.grounded = False
            self.body.platform = None

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.LeftButton or self._press is None:
            return
        self.state.pressing = False
        held_ms = (time.monotonic() - self._press[1]) * 1000.0
        if self._dragging:
            vx, vy = self._velocity()
            self.body.held = False
            self.body.vx = max(-2500.0, min(2500.0, vx))
            self.body.vy = max(-2500.0, min(2500.0, vy))
            self.body.drop_through = self.body.vy >= 800.0
            self.body.omega += self.body.vx * 0.35
            self.drag_ended.emit()
            speed = math.hypot(self.body.vx, self.body.vy)
            if speed >= THROW_MIN_SPEED:
                self.thrown.emit(speed)
        elif held_ms <= POKE_MAX_MS and self.state.allow_poke:
            self.poked.emit()
        self._press = None
        self._dragging = False

    def contextMenuEvent(self, event):
        self.menu_requested.emit(event.globalPos())

    def wheelEvent(self, event):
        if not self.state.allow_drag:
            return
        step = event.angleDelta().y() / 120.0 * 20.0
        if self.body.held:
            self._held_angle += step
        else:
            self.body.omega += step * 12.0
            if self.body.grounded:
                self.body.jump(0.0, -250.0)

    def _velocity(self, now=None):
        t_now = time.monotonic() if now is None else now
        fresh = [s for s in self._samples if t_now - s[0] < 0.12]
        if len(fresh) < 2:
            return 0.0, 0.0
        t0, x0, y0 = fresh[0]
        t1, x1, y1 = fresh[-1]
        dt = max(t1 - t0, 1e-3)
        return (x1 - x0) / dt, (y1 - y0) / dt

    @property
    def dragging(self):
        return self._dragging


def cursor_pos():
    p = QCursor.pos()
    return p.x(), p.y()
