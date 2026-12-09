from pathlib import Path
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_submodules

spec_dir = Path(SPECPATH).resolve()
repo_root = spec_dir.parent
version_file = repo_root / "VERSION"
app_version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else "5.0.0"

winrt_hidden = []
winrt_binaries = []
try:
    winrt_hidden = collect_submodules("winrt")
    winrt_binaries = collect_dynamic_libs("winrt")
except Exception:
    winrt_hidden = [
        "winrt.runtime",
        "winrt.windows.media.control",
        "winrt.windows.foundation",
        "winrt.windows.foundation.collections",
        "winrt.windows.storage.streams",
    ]

datas = [
    (str(spec_dir / "assets"), "assets"),
    (str(spec_dir / "pets"), "pets"),
]
if version_file.is_file():
    datas.append((str(version_file), "."))

icon_path = spec_dir / "assets" / "comum" / "pestinha.ico"

a = Analysis(
    [str(spec_dir / "main.py")],
    pathex=[str(spec_dir)],
    binaries=winrt_binaries,
    datas=datas,
    hiddenimports=[
        "win32timezone",
        "PySide6.QtMultimedia",
        "pestinha.core.autonomy",
        "pestinha.core.cognitive_v6_layers",
        "pestinha.core.cognitive_v7_layers",
        "pestinha.core.cuda_brain_backend",
        "pestinha.core.emotion_debug",
        "pestinha.core.expression_planner",
        "pestinha.core.interactive_cards",
        "pestinha.core.meme_engine",
        "pestinha.core.music_composer",
        "pestinha.core.self_identity",
        "pestinha.core.self_module_forge",
        "pestinha.core.vector_memory",
        "pestinha.plataforma.audio_router",
        "pestinha.plataforma.cuda_driver",
        "pestinha.plataforma.cuda_loader",
        "pestinha.plataforma.mic_listener",
        "pestinha.plataforma.user_identity",
        "pestinha.services.hybrid_cortex",
        "pestinha.services.music_player",
        "pestinha.services.neural_worker",
        "pestinha.services.speech_recognition_svc",
        "pestinha.services.voice_engine",
        "pestinha.services.vram_orchestrator",
        "pestinha.ui.emotion_debug_dialog",
        "pestinha.world.interactive_card",
        "pestinha.world.meme_card",
        "pestinha.world.toys_extra",
        *winrt_hidden,
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DRender",
        "PySide6.Qt3DInput",
        "PySide6.Qt3DLogic",
        "PySide6.Qt3DAnimation",
        "PySide6.Qt3DExtras",
        "PySide6.QtQuick",
        "PySide6.QtQuickWidgets",
        "PySide6.QtQml",
        "PySide6.QtMultimediaWidgets",
        "PySide6.QtWebChannel",
        "PySide6.QtDesigner",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtGraphs",
        "tkinter",
        "cupy",
        "cupy_backends",
        "torch",
        "faster_whisper",
        "ctranslate2",
        "piper",
        "onnxruntime",
        "edge_tts",
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=f"PestinhaPlus_v{app_version}",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_path) if icon_path.is_file() else None,
)
