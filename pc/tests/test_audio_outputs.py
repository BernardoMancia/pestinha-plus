import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from pestinha.core.audio_sense import AudioAnalyzer, perceptual_level
from pestinha.paths import Paths
from pestinha.plataforma.audio_outputs import SystemAudioListener
from pestinha.sense.senses import ComputerSenses
from pestinha.settings_store import SettingsStore
from pestinha.ui.plus_hub import PlusHubDialog


SAMPLE_DEVICES_SECONDARY_PLAYING = [
    {"id": "hdmi", "name": "Áudio Digital (HDMI)", "peak": 0.0, "is_default": True},
    {"id": "headset", "name": "Alto-falantes (GAMING HEADSETS)", "peak": 0.42, "is_default": False},
    {"id": "odyssey", "name": "Odyssey G40B", "peak": 0.0, "is_default": False},
    {"id": "steam", "name": "Steam Streaming Speakers", "peak": 0.18, "is_default": False},
]


def _qapp():
    return QApplication.instance() or QApplication([])


def test_perceptual_level_gate_and_sensitivity():
    assert perceptual_level(0.0) == 0.0
    assert perceptual_level(0.005) == 0.0
    mid = perceptual_level(0.25, sensitivity=1.0)
    assert 0.35 < mid < 0.70
    boosted = perceptual_level(0.25, sensitivity=2.0)
    assert boosted > mid
    assert perceptual_level(1.0, sensitivity=3.0) == 1.0


def test_analyzer_hears_all_outputs_including_non_default():
    ana = AudioAnalyzer(sensitivity=1.0)
    st = ana.update(SAMPLE_DEVICES_SECONDARY_PLAYING, dt=0.05, now=1.0)
    assert st["total_devices"] == 4
    assert st["active_count"] == 2
    assert st["active_device"] == "Alto-falantes (GAMING HEADSETS)"
    assert st["raw_peak"] == 0.42
    assert st["level"] > 0.25

    ana.set_enabled_ids(["hdmi"])
    st2 = ana.update(SAMPLE_DEVICES_SECONDARY_PLAYING, dt=0.05, now=1.1)
    assert st2["active_count"] == 0
    assert st2["raw_peak"] == 0.0

    ana.set_enabled_ids(None)
    st3 = ana.update(SAMPLE_DEVICES_SECONDARY_PLAYING, dt=0.05, now=1.2)
    assert st3["active_count"] == 2
    assert st3["active_device"] == "Alto-falantes (GAMING HEADSETS)"


def test_analyzer_beat_groove_bpm_and_loud_spike_suppression():
    ana = AudioAnalyzer(sensitivity=1.0)
    t = 0.0
    beats = 0
    for step in range(120):
        t += 0.05
        is_kick = (step % 10) == 0
        peak = 0.68 if is_kick else 0.10
        devs = [{"id": "d1", "name": "Headset", "peak": peak, "is_default": False}]
        st = ana.update(devs, dt=0.05, now=t)
        if st["beat_hit"]:
            beats += 1
    assert beats >= 4
    assert st["groove"] > 0.35
    assert 90.0 <= st["bpm"] <= 150.0

    quiet = AudioAnalyzer(sensitivity=1.0)
    for step in range(20):
        quiet.update([{"id": "d1", "name": "HDMI", "peak": 0.0, "is_default": True}], dt=0.05, now=step * 0.05)
    suppressed = quiet.update(
        [{"id": "d1", "name": "HDMI", "peak": 0.92, "is_default": True}],
        dt=0.05,
        now=1.5,
        suppress_self=True,
    )
    assert suppressed["loud_spike"] is False
    assert suppressed["beat_hit"] is False

    bang = quiet.update(
        [{"id": "d1", "name": "HDMI", "peak": 0.92, "is_default": True}],
        dt=0.05,
        now=1.6,
        suppress_self=False,
    )
    assert bang["loud_spike"] is True


def test_computer_senses_receives_real_audio_without_spotify():
    cs = ComputerSenses()
    cs.last = time.monotonic() - 1.0
    intensities = cs.update("IDLE", 0.0, {}, audio_level=0.8, audio_beat=0.6)
    assert intensities["SOUND"] > 0.5
    assert intensities["NOVELTY"] >= 0.2


def test_app_and_hub_multi_output_audio_integration(tmp_path, monkeypatch):
    _qapp()
    import pestinha.app as app_mod

    monkeypatch.setattr(app_mod, "PanicHotkey", lambda: SimpleNamespace(ok=True, pressed=Mock()))
    paths = Paths(root=tmp_path)
    store = SettingsStore(paths)
    app = app_mod.PestinhaApp(store, paths)
    for timer in app.findChildren(app_mod.QTimer):
        timer.stop()
    try:
        assert app.perms["ouvir_audio"] is True
        monkeypatch.setattr(
            app.audio_listener,
            "snapshot",
            lambda: {
                "available": True,
                "running": True,
                "devices": SAMPLE_DEVICES_SECONDARY_PLAYING,
                "max_peak": 0.42,
                "active_count": 2,
                "active_device": "Alto-falantes (GAMING HEADSETS)",
                "updated_at": time.monotonic(),
            },
        )
        app.pet.show()
        for _ in range(12):
            app.last_frame = time.monotonic() - 0.05
            app.frame()
        app.senses.last = time.monotonic() - 0.5
        app.think()

        assert app.audio_state()["active_device"] == "Alto-falantes (GAMING HEADSETS)"
        assert app.pet._audio_level > 0.35
        assert app.intensities["SOUND"] > 0.25

        hub = PlusHubDialog(app, initial_tab=1)
        hub._refresh_audio_panel()
        assert hub.list_audio_outputs.count() == 4
        assert hub.bar_audio_level.value() > 30
        assert "GAMING HEADSETS" in hub.lbl_audio_live.text()
        hub.close()

        app.set_audio_prefs(sensitivity=1.5, dance_react=False, selected_ids=["headset"])
        assert app.audio_analyzer.sensitivity == 1.5
        assert app.pet.audio_dance_enabled is False
        assert app.audio_analyzer.enabled_ids == {"headset"}

        app.apply_perms({**app.perms, "ouvir_audio": False})
        assert app.pet._audio_level == 0.0
    finally:
        app.audio_listener.stop()
        app.tray.icon.hide()
        app.pet.close()
        app.ball.close()
        app.mesa.fechar()
        app.festa.fechar()
        app.revolucao.fechar()


def test_windows_core_audio_listener_smoke():
    if sys.platform != "win32":
        return
    lst = SystemAudioListener(poll_interval=0.03)
    assert lst.start(force=True) is True
    time.sleep(0.15)
    snap = lst.snapshot()
    lst.stop()
    assert snap["available"] is True
    assert isinstance(snap["devices"], list)
