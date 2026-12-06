from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPen, QRadialGradient

from .. import config
from ..body.desenho_rosto import PADRAO, draw_face
from ..core.emotion import EYE_SHAPES


def render_lockscreen_image(
    output_path: Path,
    pet_name: str,
    aparencia=PADRAO,
    emotion: str = "feliz",
    quote: str = "",
    iq: int = 100,
    stage: str = "Esperto",
    level: int = 1,
    neurons: int = 1340,
    synapses: int = 121451,
    width: int = 1920,
    height: int = 1080,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = QImage(int(width), int(height), QImage.Format_ARGB32)
    img.fill(QColor("#0a100d"))

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)

    hour = datetime.now().hour
    grad = QLinearGradient(0, 0, width, height)
    if 6 <= hour < 18:
        grad.setColorAt(0.0, QColor("#10221b"))
        grad.setColorAt(0.55, QColor("#152c22"))
        grad.setColorAt(1.0, QColor("#0c1813"))
    else:
        grad.setColorAt(0.0, QColor("#090e14"))
        grad.setColorAt(0.55, QColor("#111b22"))
        grad.setColorAt(1.0, QColor("#0b120e"))
    p.fillRect(0, 0, width, height, grad)

    accent = aparencia.moldura if hasattr(aparencia, "moldura") else QColor("#63e56f")
    glow = QRadialGradient(QPointF(width * 0.5, height * 0.48), width * 0.34)
    c_glow = QColor(accent)
    c_glow.setAlpha(55)
    glow.setColorAt(0.0, c_glow)
    glow.setColorAt(1.0, QColor(0, 0, 0, 0))
    p.fillRect(0, 0, width, height, glow)

    p.save()
    p.translate(width * 0.5, height * 0.47)
    scale = min(width / 1920.0, height / 1080.0) * 3.1
    p.scale(scale, scale)
    shape = dict(EYE_SHAPES.get(emotion, EYE_SHAPES["feliz"]))
    draw_face(p, shape, gaze=(0.0, 0.0), blink=1.0, emotion=emotion, carinho=(emotion == "feliz"), aparencia=aparencia)
    p.restore()

    card_w = min(width * 0.68, 1260)
    card_h = 200
    card_x = (width - card_w) / 2.0
    card_y = height * 0.72
    p.setBrush(QColor(14, 22, 18, 210))
    p.setPen(QPen(accent, 2.5))
    p.drawRoundedRect(QRectF(card_x, card_y, card_w, card_h), 24, 24)

    p.setPen(accent)
    p.setFont(QFont("Segoe UI", 22, QFont.Bold))
    syn_fmt = f"{int(synapses):,}".replace(",", ".")
    neu_fmt = f"{int(neurons):,}".replace(",", ".")
    header = f"{pet_name} · Nível {int(level)} · QI {int(iq)} ({stage}) · {neu_fmt} neurônios / {syn_fmt} sinapses"
    p.drawText(QRectF(card_x + 28, card_y + 18, card_w - 56, 46), Qt.AlignCenter, header)

    p.setPen(QColor("#eef7f0"))
    p.setFont(QFont("Segoe UI", 20))
    msg = (quote or f"{pet_name} está de guarda na sua tela bloqueada!").strip()
    p.drawText(QRectF(card_x + 36, card_y + 72, card_w - 72, 92), Qt.AlignCenter | Qt.TextWordWrap, f'"{msg}"')

    p.setPen(QColor("#8aa592"))
    p.setFont(QFont("Consolas", 13))
    stamp = time.strftime(f"Pestinha+ v{config.APP_VERSAO} · Atualizado em %d/%m/%Y %H:%M")
    p.drawText(QRectF(card_x + 24, card_y + card_h - 36, card_w - 48, 28), Qt.AlignCenter, stamp)
    p.end()

    img.save(str(output_path), "PNG")
    return output_path


def apply_windows_lockscreen_wallpaper(image_path: Path, runner=None) -> tuple[bool, str]:
    image_path = Path(image_path).resolve()
    if not image_path.is_file():
        return False, "Imagem da tela de bloqueio não encontrada."
    if runner is None and sys.platform != "win32":
        return False, "Aplicação de tela de bloqueio nativa disponível apenas no Windows."
    escaped = str(image_path).replace("'", "''")
    ps_script = (
        "$ErrorActionPreference='Stop';"
        "[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime] | Out-Null;"
        "[Windows.System.UserProfile.LockScreen,Windows.System.UserProfile,ContentType=WindowsRuntime] | Out-Null;"
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime;"
        "$asTaskGeneric=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0];"
        "$asTaskAction=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' })[0];"
        "$getOp=[Windows.Storage.StorageFile]::GetFileFromPathAsync('" + escaped + "');"
        "$file=$asTaskGeneric.MakeGenericMethod([Windows.Storage.StorageFile]).Invoke($null,@($getOp)).GetAwaiter().GetResult();"
        "$setOp=[Windows.System.UserProfile.LockScreen]::SetImageFileAsync($file);"
        "$asTaskAction.Invoke($null,@($setOp)).GetAwaiter().GetResult();"
        "Write-Output 'LOCKSCREEN_OK'"
    )
    try:
        exec_fn = runner or subprocess.run
        extra_kw = {}
        if runner is None and sys.platform == "win32":
            extra_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = exec_fn(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
            **extra_kw,
        )
        if res.returncode == 0 and "LOCKSCREEN_OK" in (res.stdout or ""):
            return True, "Wallpaper da Tela de Bloqueio do Windows atualizado com sucesso!"
        err = (res.stderr or res.stdout or "").strip()[:180]
        return False, f"Imagem salva em {image_path.name}, mas o Windows recusou atualização automática ({err or 'política do sistema'})."
    except Exception as exc:
        return False, f"Imagem salva em {image_path.name}, erro ao aplicar WinRT: {exc}"
