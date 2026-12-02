import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest
from PySide6.QtWidgets import QApplication

from pestinha.world.fireworks import Fireworks


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_fogo_sobe_e_explode(qapp):
    f = Fireworks()
    f.launch(400, 400)
    assert f.rocket is not None and f.isVisible()
    for _ in range(80):
        f._step()
    assert f.rocket is None
    assert len(f.sparks) > 0
    for _ in range(200):
        f._step()
    assert f.sparks == [] and not f.isVisible()
    f.close()


def test_fogo_so_quando_euforia_cheia_e_feliz(tmp_path):
    from pestinha.mind.festa import FestaController

    class Corpo:
        x, y = 100.0, 100.0

    festa = FestaController(lambda: False)
    try:
        for i in range(60):
            festa.tick(100.0 + i * 0.1, {"CHEER": 12.0}, "feliz", Corpo(), True)
        assert festa.pronto_em > 100.0
        before = festa.pronto_em
        for i in range(60):
            festa.tick(200.0 + i * 0.1, {"CHEER": 0.0}, "contente", Corpo(), True)
        assert festa.pronto_em == before
    finally:
        festa.fechar()
