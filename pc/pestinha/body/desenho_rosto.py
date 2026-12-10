import math
import re
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainterPath, QPen, QPolygonF

from ..ajustes import ZZZ_PERIODO as ZZZ_PERIOD, ZZZ_QUANTIDADE as ZZZ_COUNT

from .pet_art import eye_params_for_art, load_pet_art, resolve_art_id

BODY_W, BODY_H = 120, 90
FRAME = QColor("#63e56f")
SHELL = QColor("#101512")
SCREEN = QColor("#171e19")
EYE = QColor("#3ee877")
SHINE = QColor("#c8ffd8")

ACESSORIOS = (
    "oculos",
    "gravata",
    "aura_neon",
    "faixa",
    "barba",
    "laco",
    "oculos_escuros",
    "elmo_viking",
    "coroa",
    "chapeu_mago",
    "fone_gamer",
    "capa",
    "asas",
    "bigode",
    "cartola",
    "pirata",
    "jetpack",
    "halo_sinaptico",
    "oculos_neural",
    "coroa_quantica",
    "asas_fotonicas",
    "visor_holografico",
    "colar_runico",
    "aura_singularidade",
    "antena_cosmica",
    "colar_pizza",
    "juba_neon",
    "coleira_goodboy",
    "chapeu_chef",
    "chifres_dragao",
)
COR_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
COR_PADRAO_ACESSORIO = {
    "aura_neon": "#00e5ff",
    "faixa": "#188b4b",
    "gravata": "#b3261e",
    "barba": "#e8e9e6",
    "laco": "#e76caa",
    "oculos": "#e8e8e8",
    "oculos_escuros": "#263238",
    "elmo_viking": "#77929c",
    "coroa": "#ffd54f",
    "chapeu_mago": "#7e57c2",
    "fone_gamer": "#4fc3f7",
    "capa": "#e53935",
    "asas": "#80deea",
    "bigode": "#5d4037",
    "cartola": "#26222e",
    "pirata": "#1e272e",
    "jetpack": "#546e7a",
    "halo_sinaptico": "#00f5d4",
    "oculos_neural": "#7c4dff",
    "coroa_quantica": "#00e5ff",
    "asas_fotonicas": "#ff6ec7",
    "visor_holografico": "#18ffff",
    "colar_runico": "#ffd740",
    "aura_singularidade": "#b388ff",
    "antena_cosmica": "#69f0ae",
    "colar_pizza": "#ffb300",
    "juba_neon": "#00f0ff",
    "coleira_goodboy": "#29b6f6",
    "chapeu_chef": "#f5f4ec",
    "chifres_dragao": "#d4eefc",
}


@dataclass(frozen=True)
class Aparencia:
    moldura: QColor = field(default_factory=lambda: QColor(FRAME))
    casca: QColor = field(default_factory=lambda: QColor(SHELL))
    tela: QColor = field(default_factory=lambda: QColor(SCREEN))
    olho: QColor = field(default_factory=lambda: QColor(EYE))
    brilho: QColor = field(default_factory=lambda: QColor(SHINE))
    acessorios: tuple = ()


CAMPOS_DE_COR = ("moldura", "casca", "tela", "olho", "brilho")


def aparencia_de(dados):
    if not isinstance(dados, dict):
        return Aparencia()
    cores = {
        k: QColor(dados[k])
        for k in CAMPOS_DE_COR
        if isinstance(dados.get(k), str) and COR_HEX.match(dados[k])
    }
    pedidos = dados.get("acessorios")
    acessorios = []
    if isinstance(pedidos, dict):
        for nome in ACESSORIOS:
            if nome in pedidos:
                cor = pedidos[nome]
                cor = cor if isinstance(cor, str) and COR_HEX.match(cor) else COR_PADRAO_ACESSORIO[nome]
                acessorios.append((nome, QColor(cor)))
    return Aparencia(**cores, acessorios=tuple(acessorios))


def aparencia_para_dict(ap: Aparencia) -> dict:
    return {
        "moldura": ap.moldura.name(),
        "casca": ap.casca.name(),
        "tela": ap.tela.name(),
        "olho": ap.olho.name(),
        "brilho": ap.brilho.name(),
        "acessorios": {nome: cor.name() for nome, cor in ap.acessorios},
    }


PADRAO = Aparencia()


def lerp_shape(current, target, k):
    return {key: current[key] + (target[key] - current[key]) * k for key in target}


def draw_face(
    p,
    shape,
    gaze=(0.0, 0.0),
    blink=1.0,
    emotion="observando",
    carinho=False,
    aparencia=PADRAO,
    pet_id=None,
    hd_art=False,
    art_dir=None,
    jetpack_thrust=0.0,
    jetpack_phase=0.0,
    wink_side=0,
    blush=0.0,
    star_eyes=False,
    purr_glow=0.0,
    yawn=0.0,
):
    a = aparencia
    ac_map = dict(a.acessorios)
    art_pm = None
    baked: set[str] = set()
    art_id = "bryan"
    if hd_art:
        art_id, baked = resolve_art_id(pet_id, a.acessorios)
        art_pm = load_pet_art(art_id, a.moldura, art_dir=art_dir)

    if purr_glow > 0.02:
        p.save()
        glow_col = QColor("#ff80ab")
        glow_col.setAlpha(int(min(130, 45 + 75 * purr_glow)))
        p.setPen(Qt.NoPen)
        p.setBrush(glow_col)
        rad = 68.0 + 8.0 * purr_glow
        p.drawEllipse(QPointF(0, 0), rad, rad * 0.80)
        p.restore()

    if "aura_neon" in ac_map:
        _aura_neon(p, ac_map["aura_neon"])
    if "aura_singularidade" in ac_map:
        _aura_singularidade(p, ac_map["aura_singularidade"])
    if "capa" in ac_map:
        _capa(p, ac_map["capa"])
    if "asas" in ac_map:
        _asas(p, ac_map["asas"])
    if "asas_fotonicas" in ac_map:
        _asas_fotonicas(p, ac_map["asas_fotonicas"])
    if "jetpack" in ac_map:
        _jetpack(p, ac_map["jetpack"], thrust=jetpack_thrust, phase=jetpack_phase)

    if art_pm is not None:
        p.save()
        p.setRenderHint(p.RenderHint.SmoothPixmapTransform, True)
        p.drawPixmap(QRectF(-66, -66, 132, 132), art_pm, QRectF(art_pm.rect()))
        p.restore()
    else:
        grad_f = QLinearGradient(-BODY_W / 2, -BODY_H / 2, BODY_W / 2, BODY_H / 2)
        grad_f.setColorAt(0.0, a.moldura.lighter(130))
        grad_f.setColorAt(0.45, a.moldura)
        grad_f.setColorAt(1.0, a.moldura.darker(140))
        p.setPen(QPen(grad_f, 5))
        p.setBrush(a.casca)
        p.drawRoundedRect(QRectF(-BODY_W / 2, -BODY_H / 2, BODY_W, BODY_H), 20, 20)
        grad_s = QLinearGradient(0, -BODY_H / 2 + 11, 0, BODY_H / 2 - 11)
        grad_s.setColorAt(0.0, a.casca)
        grad_s.setColorAt(1.0, a.tela)
        p.setPen(Qt.NoPen)
        p.setBrush(grad_s)
        p.drawRoundedRect(QRectF(-BODY_W / 2 + 11, -BODY_H / 2 + 11, BODY_W - 22, BODY_H - 22), 12, 12)

    if "faixa" in ac_map and "faixa" not in baked:
        _faixa(p, ac_map["faixa"])
    if "gravata" in ac_map and "gravata" not in baked:
        _gravata(p, ac_map["gravata"])
    if "colar_runico" in ac_map:
        _colar_runico(p, ac_map["colar_runico"])
    if "colar_pizza" in ac_map and "colar_pizza" not in baked:
        _colar_pizza(p, ac_map["colar_pizza"])
    if "coleira_goodboy" in ac_map and "coleira_goodboy" not in baked:
        _coleira_goodboy(p, ac_map["coleira_goodboy"])

    w_mul, h_mul, dy_off = eye_params_for_art(art_id) if art_pm is not None else (1.0, 1.0, 0.0)
    eye_sep = (15.5 if w_mul < 0.70 else 18.0) if art_pm is not None else 24.0

    if emotion == "drama_morto":
        p.setPen(QPen(a.olho, 5, Qt.SolidLine, Qt.RoundCap))
        for side in (-1, 1):
            cx, cy = side * eye_sep, shape["dy"] + dy_off
            p.drawLine(QPointF(cx - 11, cy - 11), QPointF(cx + 11, cy + 11))
            p.drawLine(QPointF(cx - 11, cy + 11), QPointF(cx + 11, cy - 11))
        p.setPen(Qt.NoPen)
    elif carinho or emotion == "orgulhoso":
        p.setPen(QPen(QColor("#ffd54f") if emotion == "orgulhoso" else a.olho, 5, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for side in (-1, 1):
            cx, cy = side * eye_sep, shape["dy"] + dy_off
            p.drawArc(QRectF(cx - 14, cy - 8, 28, 20), 0, 180 * 16)
        p.setPen(Qt.NoPen)
    elif emotion == "apaixonado":
        _draw_heart_eyes(p, eye_sep, shape["dy"] + dy_off)
    else:
        _olhos(
            p,
            shape,
            gaze,
            blink,
            emotion,
            a,
            w_mul=w_mul,
            h_mul=h_mul,
            dy_off=dy_off,
            eye_sep=eye_sep,
            wink_side=wink_side,
            star_eyes=bool(star_eyes or emotion in ("empolgado", "inspirado")),
        )

    eff_blush = max(float(blush), 0.95 if emotion == "envergonhado" else (0.75 if emotion == "apaixonado" else 0.0))
    if eff_blush > 0.02:
        p.save()
        bc = QColor(255, 118, 156, int(min(200, 155 * eff_blush)))
        p.setPen(Qt.NoPen)
        p.setBrush(bc)
        for side in (-1, 1):
            p.drawEllipse(QPointF(side * (eye_sep + 13.0), shape["dy"] + dy_off + 14.0), 8.5, 5.0)
        p.restore()

    if emotion == "confuso":
        p.save()
        p.setPen(QColor("#ffd54f"))
        p.setFont(QFont("Segoe UI", 13, QFont.Bold))
        p.drawText(QRectF(26, -54, 24, 24), Qt.AlignCenter, "?")
        p.restore()
    elif emotion == "envergonhado":
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#80d8ff"))
        drop = QPainterPath()
        drop.moveTo(34, -22)
        drop.quadTo(40, -11, 34, -8)
        drop.quadTo(28, -11, 34, -22)
        p.drawPath(drop)
        p.restore()
    elif emotion == "inspirado":
        p.save()
        p.setPen(QPen(QColor("#fff59d"), 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(0, -56), QPointF(0, -46))
        p.drawLine(QPointF(-8, -52), QPointF(-3, -46))
        p.drawLine(QPointF(8, -52), QPointF(3, -46))
        p.restore()
    elif emotion == "travesso":
        p.save()
        p.setPen(QPen(a.olho, 2.5, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        sm = QPainterPath()
        sm.moveTo(-10, shape["dy"] + dy_off + 18)
        sm.quadTo(-4, shape["dy"] + dy_off + 24, 0, shape["dy"] + dy_off + 19)
        sm.quadTo(4, shape["dy"] + dy_off + 24, 10, shape["dy"] + dy_off + 18)
        p.drawPath(sm)
        p.restore()

    if yawn > 0.08:
        p.save()
        p.setPen(QPen(a.olho, 2.5))
        p.setBrush(QColor(18, 24, 20, 215))
        p.drawEllipse(QPointF(0.0, shape["dy"] + dy_off + 20.0), 6.0 + 4.5 * yawn, 4.5 + 6.5 * yawn)
        p.restore()

    if "barba" in ac_map and "barba" not in baked:
        _barba(p, ac_map["barba"])
    if "bigode" in ac_map:
        _bigode(p, ac_map["bigode"])
    if "oculos" in ac_map:
        _oculos(p, ac_map["oculos"])
    if "oculos_escuros" in ac_map:
        _oculos_escuros(p, ac_map["oculos_escuros"])
    if "oculos_neural" in ac_map:
        _oculos_neural(p, ac_map["oculos_neural"])
    if "visor_holografico" in ac_map:
        _visor_holografico(p, ac_map["visor_holografico"])
    if "fone_gamer" in ac_map:
        _fone_gamer(p, ac_map["fone_gamer"])
    if "laco" in ac_map and "laco" not in baked:
        _laco(p, ac_map["laco"])
    if "elmo_viking" in ac_map and "elmo_viking" not in baked:
        _elmo_viking(p, ac_map["elmo_viking"])
    if "coroa" in ac_map:
        _coroa(p, ac_map["coroa"])
    if "coroa_quantica" in ac_map:
        _coroa_quantica(p, ac_map["coroa_quantica"])
    if "halo_sinaptico" in ac_map:
        _halo_sinaptico(p, ac_map["halo_sinaptico"])
    if "antena_cosmica" in ac_map:
        _antena_cosmica(p, ac_map["antena_cosmica"])
    if "chapeu_mago" in ac_map:
        _chapeu_mago(p, ac_map["chapeu_mago"])
    if "cartola" in ac_map:
        _cartola(p, ac_map["cartola"])
    if "pirata" in ac_map:
        _pirata(p, ac_map["pirata"])
    if "juba_neon" in ac_map and "juba_neon" not in baked:
        _juba_neon(p, ac_map["juba_neon"])
    if "chapeu_chef" in ac_map and "chapeu_chef" not in baked:
        _chapeu_chef(p, ac_map["chapeu_chef"])
    if "chifres_dragao" in ac_map and "chifres_dragao" not in baked:
        _chifres_dragao(p, ac_map["chifres_dragao"])


def _olhos(p, shape, gaze, blink, emotion, a, w_mul=1.0, h_mul=1.0, dy_off=0.0, eye_sep=24.0, wink_side=0, star_eyes=False):
    gx, gy = gaze
    for side in (-1, 1):
        cx = side * eye_sep + gx * (3.5 if w_mul < 0.95 else 4.0)
        cy = shape["dy"] + dy_off + gy * (2.5 if w_mul < 0.95 else 3.0)
        if wink_side == side:
            p.save()
            p.setPen(QPen(a.olho, 4.5, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(cx - 12, cy - 6, 24, 16), 0, 180 * 16)
            p.restore()
            continue
        w = shape["w"] * w_mul
        h = shape["h"] * blink * h_mul
        if emotion == "curioso" and side == 1:
            h *= 1.15
        elif emotion == "confuso" and side == -1:
            h *= 0.72
            w *= 0.85
        elif emotion == "sarcastico":
            cx += 3.5
            if side == 1:
                h *= 0.78
        h = max(h, 3.0)
        top = cy - h / 2

        eye = QPainterPath()
        eye.addRoundedRect(QRectF(cx - w / 2, top, w, h), min(w, h) * 0.38, min(w, h) * 0.38)

        if blink > 0.5:
            outer_x = cx + side * w / 2
            inner_x = cx - side * w / 2
            lid = QPainterPath()
            lid.addPolygon(QPolygonF([
                QPointF(outer_x + side * 4, top - 40),
                QPointF(inner_x - side * 4, top - 40),
                QPointF(inner_x - side * 4, top + shape["inner"] * h),
                QPointF(outer_x + side * 4, top + shape["outer"] * h),
            ]))
            eye = eye.subtracted(lid)
            if shape["smile"] > 0.02:
                cut = QPainterPath()
                ch = h * shape["smile"] * 1.6
                cut.addEllipse(QRectF(cx - w * 0.75, top + h - ch * 0.45, w * 1.5, ch))
                eye = eye.subtracted(cut)

        egrad = QLinearGradient(0, top, 0, top + h)
        egrad.setColorAt(0.0, a.olho.lighter(122))
        egrad.setColorAt(1.0, a.olho.darker(110))
        p.setBrush(egrad)
        p.drawPath(eye)

        if blink > 0.5 and h >= 8:
            p.save()
            if star_eyes:
                p.setClipPath(eye)
                p.setPen(QPen(QColor("#fff59d"), 2.2, Qt.SolidLine, Qt.RoundCap))
                sx, sy = cx, top + h * 0.45
                p.drawLine(QPointF(sx - 6, sy), QPointF(sx + 6, sy))
                p.drawLine(QPointF(sx, sy - 6), QPointF(sx, sy + 6))
                p.drawLine(QPointF(sx - 4, sy - 4), QPointF(sx + 4, sy + 4))
                p.drawLine(QPointF(sx - 4, sy + 4), QPointF(sx + 4, sy - 4))
                p.setPen(Qt.NoPen)
                p.restore()
                continue
            p.setClipPath(eye)
            p.setBrush(a.brilho)
            sx = cx - w * 0.18 + gx * 3
            sy = top + h * (0.24 + max(shape["inner"], shape["outer"]) * 0.6) + gy * 2
            p.drawEllipse(QPointF(sx, sy), 3.4, 3.4)
            p.restore()


def _aura_neon(p, cor):
    p.save()
    p.setBrush(Qt.NoBrush)
    for expand, alpha, width in ((12, 55, 6), (8, 95, 4), (4, 155, 2.5)):
        c = QColor(cor)
        c.setAlpha(alpha)
        p.setPen(QPen(c, width))
        p.drawRoundedRect(
            QRectF(-BODY_W / 2 - expand, -BODY_H / 2 - expand, BODY_W + expand * 2, BODY_H + expand * 2),
            24 + expand * 0.4,
            24 + expand * 0.4,
        )
    p.restore()


def _oculos(p, cor):
    p.save()
    p.setBrush(Qt.NoBrush)
    for side in (-1, 1):
        lente = QRectF(side * 24 - 21, -25, 42, 52)
        vidro = QColor(cor)
        vidro.setAlpha(22)
        p.setPen(Qt.NoPen)
        p.setBrush(vidro)
        p.drawRoundedRect(lente, 10, 10)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(cor, 2))
        p.drawRoundedRect(lente, 10, 10)
        p.setPen(QPen(cor, 5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(lente.left() + 4, lente.top()), QPointF(lente.right() - 4, lente.top()))
    p.setPen(QPen(cor, 3, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(-3, -18), QPointF(3, -18))
    p.restore()


def _oculos_escuros(p, cor):
    p.save()
    lente_cor = QColor(cor)
    lente_cor.setAlpha(215)
    for side in (-1, 1):
        rect = QRectF(side * 24 - 22, -16, 44, 28)
        p.setPen(QPen(QColor("#cfd8dc"), 2))
        p.setBrush(lente_cor)
        p.drawRoundedRect(rect, 8, 8)
        p.setPen(QPen(QColor(255, 255, 255, 90), 2.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(rect.left() + 7, rect.top() + 6), QPointF(rect.left() + 18, rect.top() + 16))
    p.setPen(QPen(QColor("#cfd8dc"), 3))
    p.drawLine(QPointF(-4, -5), QPointF(4, -5))
    p.restore()


def _oculos_neural(p, cor):
    p.save()
    visor = QRectF(-46, -18, 92, 30)
    fill = QColor(cor)
    fill.setAlpha(115)
    p.setPen(QPen(cor.lighter(135), 2.4))
    p.setBrush(fill)
    p.drawRoundedRect(visor, 12, 12)
    scan = QColor("#00f5d4")
    scan.setAlpha(210)
    p.setPen(QPen(scan, 2.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(-38, -3), QPointF(-10, -3))
    p.drawLine(QPointF(10, -3), QPointF(38, -3))
    p.setPen(Qt.NoPen)
    p.setBrush(scan)
    for sx in (-44, 44):
        p.drawEllipse(QPointF(sx, -3), 3.6, 3.6)
    p.restore()


def _halo_sinaptico(p, cor):
    p.save()
    glow = QColor(cor)
    glow.setAlpha(75)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(glow, 8.0))
    p.drawEllipse(QRectF(-38, -72, 76, 18))
    p.setPen(QPen(cor.lighter(130), 2.8))
    p.drawEllipse(QRectF(-38, -72, 76, 18))
    p.setPen(Qt.NoPen)
    node_col = QColor("#ffffff")
    for nx, ny in ((-34, -63), (-16, -71), (0, -56), (16, -71), (34, -63)):
        p.setBrush(cor)
        p.drawEllipse(QPointF(nx, ny), 4.2, 4.2)
        p.setBrush(node_col)
        p.drawEllipse(QPointF(nx, ny), 1.8, 1.8)
    p.restore()


def _gravata(p, cor):
    p.save()
    topo = BODY_H / 2 - 24
    escura = cor.darker(145)
    grad = QLinearGradient(0, topo, 0, topo + 22)
    grad.setColorAt(0.0, cor.lighter(120))
    grad.setColorAt(1.0, cor.darker(120))
    p.setPen(QPen(escura, 1.3))
    p.setBrush(grad)
    p.drawPolygon(QPolygonF([QPointF(-4.5, topo), QPointF(4.5, topo), QPointF(3.5, topo + 6), QPointF(-3.5, topo + 6)]))
    p.drawPolygon(QPolygonF([QPointF(-3.5, topo + 5), QPointF(3.5, topo + 5), QPointF(6.0, topo + 17),
                             QPointF(0, topo + 22), QPointF(-6.0, topo + 17)]))
    p.setPen(QPen(QColor(255, 255, 255, 70), 1.2))
    p.drawLine(QPointF(-2.5, topo + 10), QPointF(2.5, topo + 8))
    p.restore()


def _faixa(p, cor):
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(-BODY_W / 2, -BODY_H / 2, BODY_W, BODY_H), 20, 20)
    p.setClipPath(clip)
    p.setPen(Qt.NoPen)
    p.setBrush(cor)
    p.drawPolygon(QPolygonF([QPointF(-63, 45), QPointF(63, 10), QPointF(63, 30), QPointF(-63, 65)]))
    p.setBrush(QColor("#efcd58"))
    p.drawPolygon(QPolygonF([QPointF(-63, 52), QPointF(63, 17), QPointF(63, 23), QPointF(-63, 58)]))
    p.drawEllipse(QPointF(12, 37), 7, 7)
    p.setBrush(QColor("#194c92"))
    p.drawEllipse(QPointF(12, 37), 4.2, 4.2)
    p.restore()


def _barba(p, cor):
    p.save()
    grad = QLinearGradient(0, 16, 0, 50)
    grad.setColorAt(0.0, cor.lighter(112))
    grad.setColorAt(1.0, cor.darker(118))
    p.setPen(QPen(cor.darker(145), 1.4))
    p.setBrush(grad)
    path = QPainterPath()
    path.moveTo(-40, 18)
    path.quadTo(-34, 46, 0, 48)
    path.quadTo(34, 46, 40, 18)
    path.quadTo(20, 32, 0, 27)
    path.quadTo(-20, 32, -40, 18)
    path.closeSubpath()
    p.drawPath(path)
    p.restore()


def _laco(p, cor):
    p.save()
    grad = QLinearGradient(-52, -56, -16, -36)
    grad.setColorAt(0.0, cor.lighter(128))
    grad.setColorAt(1.0, cor.darker(120))
    p.setPen(QPen(cor.darker(145), 1.5))
    p.setBrush(grad)
    p.drawPolygon(QPolygonF([QPointF(-34, -46), QPointF(-53, -57), QPointF(-53, -35)]))
    p.drawPolygon(QPolygonF([QPointF(-34, -46), QPointF(-15, -57), QPointF(-15, -35)]))
    p.drawEllipse(QPointF(-34, -46), 5.5, 5.5)
    p.restore()


def _elmo_viking(p, cor):
    p.save()
    ivory = QColor("#eadfc3")
    brass = QColor("#d3b47d")
    outline = QColor("#303f44")
    for side in (1, -1):
        p.save()
        p.scale(side, 1)
        horn = QPainterPath()
        horn.moveTo(-42, -40)
        horn.cubicTo(-58, -36, -72, -46, -64, -62)
        horn.cubicTo(-63, -51, -55, -46, -44, -49)
        horn.closeSubpath()
        p.setBrush(ivory)
        p.setPen(QPen(outline, 1.5))
        p.drawPath(horn)
        p.restore()
    cap = QPainterPath()
    cap.moveTo(-46, -35)
    cap.cubicTo(-44, -52, -26, -63, 0, -62)
    cap.cubicTo(26, -63, 44, -52, 46, -35)
    cap.lineTo(46, -30)
    cap.lineTo(-46, -30)
    cap.closeSubpath()
    p.setBrush(cor)
    p.setPen(QPen(outline, 1.8))
    p.drawPath(cap)
    p.setBrush(brass)
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(-48, -38, 96, 8), 3, 3)
    p.drawRoundedRect(QRectF(-4, -62, 8, 32), 2, 2)
    p.restore()


def _coroa(p, cor):
    p.save()
    grad = QLinearGradient(0, -68, 0, -40)
    grad.setColorAt(0.0, cor.lighter(125))
    grad.setColorAt(1.0, cor.darker(115))
    p.setBrush(grad)
    p.setPen(QPen(cor.darker(160), 1.6))
    poly = QPolygonF([
        QPointF(-24, -44),
        QPointF(-28, -64),
        QPointF(-11, -52),
        QPointF(0, -68),
        QPointF(11, -52),
        QPointF(28, -64),
        QPointF(24, -44),
    ])
    p.drawPolygon(poly)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#e53935"))
    p.drawEllipse(QPointF(0, -51), 3.2, 3.2)
    p.setBrush(QColor("#29b6f6"))
    p.drawEllipse(QPointF(-14, -49), 2.3, 2.3)
    p.drawEllipse(QPointF(14, -49), 2.3, 2.3)
    p.restore()


def _chapeu_mago(p, cor):
    p.save()
    grad = QLinearGradient(-30, -84, 28, -40)
    grad.setColorAt(0.0, cor.lighter(128))
    grad.setColorAt(1.0, cor.darker(125))
    p.setBrush(grad)
    p.setPen(QPen(cor.darker(160), 1.6))
    p.drawEllipse(QRectF(-46, -50, 92, 14))
    cone = QPolygonF([QPointF(-30, -44), QPointF(4, -84), QPointF(28, -44)])
    p.drawPolygon(cone)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffd54f"))
    p.drawRoundedRect(QRectF(-28, -49, 56, 6), 2, 2)
    p.drawEllipse(QPointF(0, -64), 3.4, 3.4)
    p.restore()


def _fone_gamer(p, cor):
    p.save()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor("#263238"), 6, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(-66, -56, 132, 92), 10 * 16, 160 * 16)
    p.setPen(QPen(cor, 2.4, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(-66, -56, 132, 92), 18 * 16, 144 * 16)
    for side in (-1, 1):
        ear = QRectF(side * 63 - 9, -16, 18, 34)
        p.setBrush(QColor("#263238"))
        p.setPen(QPen(cor, 2))
        p.drawRoundedRect(ear, 7, 7)
    p.restore()


def _capa(p, cor):
    p.save()
    grad = QLinearGradient(0, -10, 0, 52)
    grad.setColorAt(0.0, cor.lighter(120))
    grad.setColorAt(1.0, cor.darker(135))
    p.setBrush(grad)
    p.setPen(QPen(cor.darker(160), 2))
    poly = QPolygonF([
        QPointF(-52, -10),
        QPointF(-74, 52),
        QPointF(0, 44),
        QPointF(74, 52),
        QPointF(52, -10),
    ])
    p.drawPolygon(poly)
    p.restore()


def _asas(p, cor):
    p.save()
    grad = QLinearGradient(0, -26, 0, 18)
    grad.setColorAt(0.0, cor.lighter(135))
    grad.setColorAt(1.0, cor.darker(118))
    p.setBrush(grad)
    p.setPen(QPen(cor.darker(155), 1.8))
    for side in (-1, 1):
        wing = QPolygonF([
            QPointF(side * 58, -6),
            QPointF(side * 84, -26),
            QPointF(side * 78, 2),
            QPointF(side * 86, 16),
            QPointF(side * 58, 18),
        ])
        p.drawPolygon(wing)
    p.restore()


def _bigode(p, cor):
    p.save()
    p.setBrush(cor)
    p.setPen(QPen(cor.darker(140), 1.2))
    for side in (-1, 1):
        path = QPainterPath()
        path.moveTo(0, 14)
        path.cubicTo(side * 12, 8, side * 26, 22, side * 32, 12)
        path.cubicTo(side * 24, 28, side * 8, 24, 0, 19)
        path.closeSubpath()
        p.drawPath(path)
    p.restore()


def _cartola(p, cor):
    p.save()
    p.setBrush(cor)
    p.setPen(QPen(QColor("#111111"), 1.6))
    p.drawRoundedRect(QRectF(-44, -50, 88, 9), 4, 4)
    p.drawRoundedRect(QRectF(-26, -84, 52, 36), 4, 4)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#e53935"))
    p.drawRect(QRectF(-25, -56, 50, 6))
    p.restore()


def _pirata(p, cor):
    p.save()
    p.setBrush(cor)
    p.setPen(QPen(QColor("#cfd8dc"), 1.5))
    hat = QPainterPath()
    hat.moveTo(-50, -40)
    hat.cubicTo(-36, -74, 36, -74, 50, -40)
    hat.closeSubpath()
    p.drawPath(hat)
    p.setBrush(QColor("#ffffff"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(0, -56), 6, 5)
    p.setPen(QPen(QColor("#ffffff"), 2))
    p.drawLine(QPointF(-8, -48), QPointF(8, -54))
    p.drawLine(QPointF(-8, -54), QPointF(8, -48))
    p.restore()


def _jetpack(p, cor, thrust=0.0, phase=0.0):
    p.save()
    t = max(0.0, min(1.0, float(thrust)))
    for side in (-1, 1):
        cx = side * 70.0
        p.setPen(QPen(cor.darker(170), 1.6))
        p.setBrush(cor.darker(130))
        strut_x = -68.0 if side < 0 else 44.0
        p.drawRoundedRect(QRectF(strut_x, -12.0, 24.0, 20.0), 4.0, 4.0)

        fin = QPolygonF([
            QPointF(cx + side * 9.0, -10.0),
            QPointF(cx + side * 19.0, 6.0),
            QPointF(cx + side * 18.0, 22.0),
            QPointF(cx + side * 8.0, 20.0),
        ])
        p.setBrush(QColor("#ff7043"))
        p.setPen(QPen(QColor("#bf360c"), 1.4))
        p.drawPolygon(fin)

        grad = QLinearGradient(cx - 11.5, -34.0, cx + 11.5, 28.0)
        grad.setColorAt(0.0, cor.lighter(155))
        grad.setColorAt(0.5, cor)
        grad.setColorAt(1.0, cor.darker(155))
        p.setBrush(grad)
        p.setPen(QPen(cor.darker(185), 1.8))
        p.drawRoundedRect(QRectF(cx - 11.5, -34.0, 23.0, 62.0), 10.0, 10.0)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#eceff1"))
        p.drawEllipse(QPointF(cx, -25.0), 7.0, 4.0)
        p.setBrush(QColor("#ff7043"))
        p.drawRect(QRectF(cx - 10.5, -16.0, 21.0, 6.0))
        core_col = QColor("#00e5ff" if t > 0.05 else "#4dd0e1")
        p.setBrush(core_col)
        p.drawEllipse(QPointF(cx + side * 2.0, 2.0), 4.2, 4.2)
        p.setBrush(QColor("#e0f7fa"))
        p.drawEllipse(QPointF(cx + side * 2.0, 1.0), 1.8, 1.8)

        nozzle = QPolygonF([
            QPointF(cx - 9.0, 27.0),
            QPointF(cx + 9.0, 27.0),
            QPointF(cx + 12.0, 38.0),
            QPointF(cx - 12.0, 38.0),
        ])
        p.setBrush(QColor("#263238"))
        p.setPen(QPen(QColor("#11171a"), 1.4))
        p.drawPolygon(nozzle)

        if t > 0.05:
            flicker = 1.0 + 0.22 * math.sin(phase * 28.0 + side * 1.4)
            outer_len = (26.0 + 30.0 * t) * flicker
            inner_len = outer_len * 0.58
            outer = QPolygonF([
                QPointF(cx - 9.0, 38.0),
                QPointF(cx + 9.0, 38.0),
                QPointF(cx, 38.0 + outer_len),
            ])
            fg = QLinearGradient(cx, 38.0, cx, 38.0 + outer_len)
            fg.setColorAt(0.0, QColor(255, 238, 88, 245))
            fg.setColorAt(0.55, QColor(255, 112, 67, 225))
            fg.setColorAt(1.0, QColor(255, 61, 0, 45))
            p.setPen(Qt.NoPen)
            p.setBrush(fg)
            p.drawPolygon(outer)

            inner = QPolygonF([
                QPointF(cx - 4.8, 38.0),
                QPointF(cx + 4.8, 38.0),
                QPointF(cx, 38.0 + inner_len),
            ])
            p.setBrush(QColor(224, 247, 250, 240))
            p.drawPolygon(inner)
    p.restore()


def _draw_heart_eyes(p, eye_sep, cy):
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ff4081"))
    for side in (-1, 1):
        cx = side * eye_sep
        heart = QPainterPath()
        heart.moveTo(cx, cy + 12)
        heart.cubicTo(cx - 17, cy + 1, cx - 16, cy - 14, cx, cy - 5)
        heart.cubicTo(cx + 16, cy - 14, cx + 17, cy + 1, cx, cy + 12)
        p.drawPath(heart)
        p.setBrush(QColor("#ff80ab"))
        p.drawEllipse(QPointF(cx - 5, cy - 4), 2.8, 2.2)
        p.setBrush(QColor("#ff4081"))
    p.restore()


def _coroa_quantica(p, cor):
    p.save()
    p.setBrush(cor)
    p.setPen(QPen(QColor("#e0f7fa"), 1.6))
    poly = QPolygonF([
        QPointF(-26, -46),
        QPointF(-30, -68),
        QPointF(-14, -56),
        QPointF(0, -76),
        QPointF(14, -56),
        QPointF(30, -68),
        QPointF(26, -46),
    ])
    p.drawPolygon(poly)
    p.setBrush(QColor("#ffffff"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(0, -60), 4.0, 4.0)
    p.restore()


def _asas_fotonicas(p, cor):
    p.save()
    c1 = QColor(cor)
    c1.setAlpha(185)
    p.setBrush(c1)
    p.setPen(QPen(QColor("#ffffff"), 1.5))
    for side in (-1, 1):
        w1 = QPolygonF([
            QPointF(side * 56, -12),
            QPointF(side * 92, -34),
            QPointF(side * 82, -2),
            QPointF(side * 94, 14),
            QPointF(side * 56, 20),
        ])
        p.drawPolygon(w1)
    p.restore()


def _visor_holografico(p, cor):
    p.save()
    fill = QColor(cor)
    fill.setAlpha(95)
    p.setBrush(fill)
    p.setPen(QPen(cor.lighter(140), 2.2))
    p.drawRoundedRect(QRectF(-48, -17, 96, 26), 10, 10)
    p.setPen(QPen(QColor("#ffffff"), 1.5))
    p.drawLine(QPointF(-40, -6), QPointF(40, -6))
    p.drawLine(QPointF(-24, 1), QPointF(24, 1))
    p.restore()


def _colar_runico(p, cor):
    p.save()
    p.setPen(QPen(cor, 2.4))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(-34, 14, 68, 28), 200 * 16, 140 * 16)
    p.setBrush(QColor("#00e5ff"))
    p.setPen(QPen(cor, 1.4))
    p.drawPolygon(QPolygonF([QPointF(0, 32), QPointF(6, 40), QPointF(0, 48), QPointF(-6, 40)]))
    p.restore()


def _aura_singularidade(p, cor):
    p.save()
    p.setBrush(Qt.NoBrush)
    for expand, alpha, width in ((16, 48, 7), (10, 95, 4), (5, 165, 2.5)):
        c = QColor(cor)
        c.setAlpha(alpha)
        p.setPen(QPen(c, width, Qt.DashLine if expand == 16 else Qt.SolidLine))
        p.drawEllipse(QPointF(0, 0), BODY_W * 0.56 + expand, BODY_H * 0.60 + expand)
    p.restore()


def _antena_cosmica(p, cor):
    p.save()
    p.setPen(QPen(cor, 3.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(0, -45), QPointF(0, -72))
    p.setBrush(QColor("#ffffff"))
    p.setPen(QPen(cor, 2.2))
    p.drawEllipse(QPointF(0, -75), 6.0, 6.0)
    p.restore()


def _colar_pizza(p, cor):
    p.save()
    p.setPen(QPen(QColor("#c62828"), 2.4, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawArc(QRectF(-34, 16, 68, 28), 200 * 16, 140 * 16)
    p.setPen(QPen(QColor("#8d4e15"), 1.6))
    p.setBrush(cor)
    slice_poly = QPolygonF([QPointF(-9, 36), QPointF(9, 36), QPointF(0, 56)])
    p.drawPolygon(slice_poly)
    p.setPen(QPen(QColor("#d9822b"), 3.0, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(-9, 36), QPointF(9, 36))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#d32f2f"))
    p.drawEllipse(QPointF(-2.5, 42.5), 2.1, 2.1)
    p.drawEllipse(QPointF(3.0, 44.0), 1.9, 1.9)
    p.drawEllipse(QPointF(0.0, 49.0), 1.8, 1.8)
    p.restore()


def _juba_neon(p, cor):
    p.save()
    glow = QColor(cor)
    glow.setAlpha(95)
    p.setPen(QPen(glow, 4.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(cor)
    tuft = QPolygonF([
        QPointF(-26, -42),
        QPointF(-16, -64),
        QPointF(-4, -54),
        QPointF(6, -70),
        QPointF(16, -54),
        QPointF(28, -62),
        QPointF(24, -40),
    ])
    p.drawPolygon(tuft)
    p.setPen(QPen(cor.darker(150), 1.8))
    p.drawPolygon(tuft)
    p.setBrush(QColor("#263238"))
    p.setPen(QPen(cor, 2.0))
    p.drawRoundedRect(QRectF(-64, -14, 10, 28), 4, 4)
    p.drawRoundedRect(QRectF(54, -14, 10, 28), 4, 4)
    p.restore()


def _coleira_goodboy(p, cor):
    p.save()
    p.setPen(QPen(cor.darker(145), 1.8))
    p.setBrush(cor)
    p.drawRoundedRect(QRectF(-44, 34, 88, 11), 5, 5)
    p.setBrush(QColor("#ffd54f"))
    p.setPen(QPen(QColor("#b28704"), 1.6))
    p.drawEllipse(QPointF(0, 48), 7.5, 7.5)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#8d5b00"))
    p.drawEllipse(QPointF(0, 49.5), 2.8, 2.2)
    for ox, oy in ((-3.0, 45.2), (0.0, 44.0), (3.0, 45.2)):
        p.drawEllipse(QPointF(ox, oy), 1.2, 1.2)
    p.restore()


def _chapeu_chef(p, cor):
    p.save()
    p.translate(-6, -44)
    p.rotate(-10)
    p.setPen(QPen(QColor("#455a64"), 1.8))
    p.setBrush(cor)
    p.drawEllipse(QPointF(-14, -16), 11, 10)
    p.drawEllipse(QPointF(0, -21), 13, 12)
    p.drawEllipse(QPointF(14, -16), 11, 10)
    p.drawRoundedRect(QRectF(-18, -14, 36, 15), 4, 4)
    p.setBrush(QColor("#14b8a6"))
    p.setPen(QPen(QColor("#0f766e"), 1.4))
    p.drawRoundedRect(QRectF(-18, -3, 36, 6), 2, 2)
    p.restore()


def _chifres_dragao(p, cor):
    p.save()
    p.setPen(QPen(cor.darker(140), 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(cor)
    for side in (-1, 1):
        horn = QPolygonF([
            QPointF(side * 22, -43),
            QPointF(side * 36, -68),
            QPointF(side * 29, -56),
            QPointF(side * 12, -45),
        ])
        p.drawPolygon(horn)
    p.setPen(QPen(QColor("#d4eefc"), 2.6, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(QPointF(-8, -38), QPointF(0, -45))
    p.drawLine(QPointF(0, -45), QPointF(8, -38))
    p.restore()


def draw_zzz(p, cx, cy, now, cor=EYE):
    for i in range(ZZZ_COUNT):
        t = ((now / ZZZ_PERIOD) + i / ZZZ_COUNT) % 1.0
        x = cx + BODY_W * 0.32 + 34 * t + 5 * math.sin(t * math.tau * 1.5)
        y = cy - BODY_H * 0.42 - 44 * t
        size = 8 + 9 * t
        alpha = int(255 * min(1.0, t * 5) * (1.0 - t) ** 0.6)
        color = QColor(cor)
        color.setAlpha(alpha)
        p.save()
        p.translate(x, y)
        p.rotate(-12 + 10 * math.sin(t * math.tau))
        p.setPen(color)
        p.setFont(QFont("Consolas", int(size), QFont.Bold))
        p.drawText(QRectF(-20, -20, 40, 40), Qt.AlignCenter, "Z")
        p.restore()
