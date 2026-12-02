from . import config


class SettingsStore:
    def __init__(self, paths):
        self.paths = paths
        self.perms = config.load_permissions(paths)

    def __getitem__(self, key):
        return self.perms[key]

    def update(self, new):
        self.perms.update(config.permissoes_validas(new))
        self.save()

    def save(self):
        try:
            config.save_permissions(self.paths, self.perms)
        except OSError as error:
            from .log import log
            log(f"[permissões] não gravou: {error}")

    def panic(self):
        self.perms["ativo"] = False
        try:
            self.save()
        except OSError as error:
            from .log import log
            log(f"[pânico] não gravou a permissão: {error} (desligado nesta sessão mesmo assim)")
