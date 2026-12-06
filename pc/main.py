import argparse
import sys
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QDialog

from pestinha import config
from pestinha import log as log_module
from pestinha.app import PestinhaApp
from pestinha.log import log
from pestinha.paths import Paths
from pestinha.plataforma.autostart import set_autostart
from pestinha.settings_store import SettingsStore
from pestinha.ui.onboarding import Onboarding
from pestinha.ui.ui import SettingsDialog, face_icon


def _install_excepthook():
    orig_hook = sys.excepthook

    def _hook(exc_type, exc_value, exc_tb):
        try:
            tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
            log(f"[erro-nao-tratado] {tb_text.strip()}")
        except Exception:
            pass
        orig_hook(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook


def _app_window_icon(paths: Paths) -> QIcon:
    ico = paths.comum / "pestinha.ico"
    if ico.is_file():
        ic = QIcon(str(ico))
        if not ic.isNull():
            return ic
    return face_icon()


def main():
    parser = argparse.ArgumentParser(description="Pestinha+")
    parser.add_argument("--direto", action="store_true", help="pula a tela inicial")
    parser.add_argument("--screensaver", action="store_true", help="abre direto no Modo Descanso animado")
    parser.add_argument("--sair-em", type=float, default=0.0, help="fecha sozinho após N segundos (teste)")
    args = parser.parse_args()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    paths = Paths()
    log_module.setup(paths.log)
    _install_excepthook()
    app.setWindowIcon(_app_window_icon(paths))

    store = SettingsStore(paths)
    perms = dict(store.perms)
    if not args.direto and not args.screensaver:
        first_time = not paths.permissions.exists()
        if first_time:
            pet_nome = config.load_pet(paths, config.escolher_pet(paths, perms["pet"]))["nome"]
            if Onboarding(pet_nome).exec() != QDialog.Accepted:
                return 0
        pending = dict(perms)
        dialog = SettingsDialog(pending, paths, first_run=True)
        dialog.changed.connect(lambda upd: pending.update(upd))
        apagado = []

        def apagar_tudo():
            import shutil
            shutil.rmtree(paths.memory, ignore_errors=False, onerror=lambda *_: None)
            apagado.append(True)
            dialog.reject()

        dialog.wipe_all.connect(apagar_tudo)
        if dialog.exec() != QDialog.Accepted or apagado:
            return 0
        store.update(pending)
        if store.perms.get("iniciar_windows"):
            set_autostart(True)

    pet_app = PestinhaApp(store, paths)
    if args.screensaver:
        QTimer.singleShot(150, pet_app.open_standby)
    if args.sair_em > 0:
        QTimer.singleShot(int(args.sair_em * 1000), pet_app.quit)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
