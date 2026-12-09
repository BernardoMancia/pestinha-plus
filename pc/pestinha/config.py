import random
import sys
from pathlib import Path

from .paths import pet_id_valido
from .store import read_json, read_lines, write_json

EMOTIONS = [
    "feliz", "contente", "observando", "curioso", "bravo", "triste", "assustado", "dramatico",
    "apaixonado", "empolgado", "sarcastico", "entediado", "orgulhoso", "confuso",
    "envergonhado", "inspirado", "travesso",
]

EMOTION_NAMES = {
    "feliz": "FELIZ",
    "contente": "CONTENTE",
    "observando": "OBSERVANDO",
    "curioso": "CURIOSO",
    "bravo": "BRAVO",
    "triste": "TRISTE",
    "assustado": "ASSUSTADO",
    "dramatico": "DRAMÁTICO",
    "dormindo": "DORMINDO",
    "apaixonado": "APAIXONADO",
    "empolgado": "EMPOLGADO",
    "sarcastico": "SARCÁSTICO",
    "entediado": "ENTEDIADO",
    "orgulhoso": "ORGULHOSO",
    "confuso": "CONFUSO",
    "envergonhado": "ENVERGONHADO",
    "inspirado": "INSPIRADO",
    "travesso": "TRAVESSO",
}

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}

PANIC_HOTKEY_TEXT = "Ctrl + Alt + Shift + B"


DEFAULT_PERMISSIONS = {
    "ativo": True,
    "pet": "bryan",
    "travessuras": False,
    "memes": True,
    "fotos": False,
    "bilhetes": True,
    "cutucar": True,
    "carinho": True,
    "arrastar": True,
    "pousar_janelas": True,
    "tela_cheia": False,
    "rotina": True,
    "modo_teste": False,
    "mostrar_emocao": False,
    "bolinha": True,
    "fogos": True,
    "iniciar_windows": False,
    "lockscreen_auto": False,
    "reacoes_comicas": True,
    "multi_monitor": True,
    "ouvir_audio": True,
    "identificar_midia": True,
    "balao_fala": True,
    "visao_tela_local": True,
    "visao_ia_tela": False,
    "enviar_memorias_nuvem": False,
    "interagir_cursor": True,
    "brincar_cursor_real": False,
    "esconder_janelas": False,
    "noticias_ptbr": True,
    "clima_tempo_real": True,
    "cotacoes_mercado": True,
    "monitor_saude_pc": True,
    "mochila_autonoma": True,
    "efeitos_climaticos": True,
    "cartoes_interativos": True,
    "ler_nome_usuario_pc": True,
}

PERMISSION_GROUPS = [
    ("Travessuras", [
        ("travessuras", "Travessuras", "Interruptor geral: sem ele, nada de memes, fotos ou bilhetes."),
        ("memes", "Trazer memes", "Imagens de pets/<pet>/memes/<emoção>/."),
        ("fotos", "Trazer fotos", "Imagens de assets/comum/fotos/."),
        ("bilhetes", "Deixar bilhetes", "Post-its com frases de pets/<pet>/recadinhos.txt."),
    ]),
    ("Interação", [
        ("cutucar", "Cutucar", "Clicar nele é uma cutucada, e ele reage."),
        ("carinho", "Carinho e aprendizado",
         "Passar o mouse para lá e para cá em cima dele é carinho. Ele aprende a gostar "
         "do que estava acontecendo quando ganhou carinho (e a desgostar de ser dispensado)."),
        ("arrastar", "Arrastar e arremessar", "Segurar, girar com a rodinha e jogar longe."),
        ("pousar_janelas", "Pousar em janelas", "Solto no ar, ele pode cair em cima da barra de título."),
    ]),
    ("Contexto", [
        ("tela_cheia", "Aparecer em tela cheia (experimental)",
         "Por padrão ele some em jogos, vídeos e apresentações."),
    ]),
    ("Rotina", [
        ("rotina", "Aprender minha rotina",
         "Grava 1 linha por minuto em memory/timeline.csv: hora, categoria de atividade, "
         "trocas de programa, ocioso. Nunca títulos, sites ou conteúdo."),
    ]),
    ("Brincadeira", [
        ("fogos", "Fogos de artifício", "Quando ele fica muito feliz, a alegria da rede pode soltar um fogo."),
        ("bolinha", "Bolinha", "Uma bolinha para ele brincar. Se você levar para longe, ele reage (pode ficar triste, bravo ou ir atrás)."),
        ("reacoes_comicas", "Reações cômicas e comentários inteligentes", "Comenta sua rotina, madrugada e solta piadas aprendidas."),
    ]),
    ("Sistema & Tela Bloqueada", [
        ("multi_monitor", "Atravessar entre múltiplos monitores", "Permite que o pet, a bolinha e o Modo Duo caminhem, pulem e sejam arrastados entre todas as telas."),
        ("ouvir_audio", "Ouvir áudio de todas as saídas do computador", "Lê apenas o volume/batida em tempo real de todas as saídas de áudio (caixas, fones, HDMI, virtual), sem gravar nem usar microfone."),
        ("identificar_midia", "Identificar músicas, YouTube, WhatsApp e Telegram", "Identifica o que está tocando via sessões locais de áudio e mídia do Windows (sem gravar áudio) para comentar cada ocasião."),
        ("balao_fala", "Mostrar balão de fala flutuante sobre o pet", "Exibe comentários sobre músicas, áudios, tela e humor direto em um balãozinho sobre o pet."),
        ("visao_tela_local", "Observar contexto visual local da tela", "Analisa brilho, cores e app/aba ativa localmente (bloqueando bancos, senhas e abas anônimas) para comentar o que está acontecendo."),
        ("visao_ia_tela", "Visão IA multimodal da tela (opcional)", "Envia prints reduzidos para Gemini Vision ou Ollama Vision local configurado no Chat IA, sempre bloqueando janelas sensíveis."),
        ("enviar_memorias_nuvem", "Enviar memórias pessoais para IA na nuvem (opcional)", "Desligado por padrão: quando desligado, fatos pessoais e memórias do pet não são enviados para APIs externas como Gemini."),
        ("interagir_cursor", "Interagir ocasionalmente com o cursor do mouse", "Permite que o pet siga, patinhe e faça graça perto da seta do mouse."),
        ("brincar_cursor_real", "Micro-cutucada real no ponteiro do mouse (opcional)", "Dá um leve empurrãozinho brincalhão no cursor apenas quando você está ocioso e fora de jogos/tela cheia."),
        ("esconder_janelas", "Esconder-se atrás de janelas conforme o humor (Espiadinha)", "Quando tímido, assustado, triste ou ninja, desce atrás da janela ativa deixando os olhinhos espiando na borda."),
        ("iniciar_windows", "Iniciar automaticamente com o Windows", "Abre o pet direto na área de trabalho ao ligar o PC (sem precisar de Admin)."),
        ("lockscreen_auto", "Atualizar wallpaper da Tela de Bloqueio automaticamente", "Atualiza a imagem da tela bloqueada do Windows com seu pet, QI e frase do momento."),
    ]),
    ("Notebook PetOS, Notícias & Mochila", [
        ("mochila_autonoma", "Mochila inteligente autônoma (pegar e guardar itens)", "Permite que o pet ande/voe até a bolinha, notebook, novos brinquedos e próprios bilhetes para guardar ou tirar sozinho."),
        ("noticias_ptbr", "Radar de notícias 100% em português (PT-BR)", "Consulta feeds RSS públicos brasileiros em HTTPS diretamente e anuncia manchetes no notebook do pet."),
        ("clima_tempo_real", "Clima & previsão do tempo (Open-Meteo PT-BR)", "Consulta o tempo atual pela cidade escolhida (sem GPS nem chave paga)."),
        ("cotacoes_mercado", "Cotações em tempo real (Dólar, Euro e Bitcoin BRL)", "Consulta cotações públicas via HTTPS direto no notebook do pet."),
        ("monitor_saude_pc", "Monitor de saúde do sistema (CPU, RAM, disco e bateria)", "Verifica métricas locais e avisa quando bateria estiver baixa ou uso de recursos muito alto."),
        ("efeitos_climaticos", "Efeitos climáticos visuais sobre o pet", "Mostra chuva/guarda-chuva, sol ou frio/cachecol conforme o clima atual."),
        ("cartoes_interativos", "Enquetes e cartões interativos criados pelo pet", "Permite que o pet crie enquetes clicáveis, mini-quiz, jokenpô, caixinha misteriosa e check-ins rápidos na tela."),
        ("ler_nome_usuario_pc", "Ler nome do usuário do computador localmente", "Detecta localmente quem está usando o computador para conversar usando seu nome de forma natural (não envia à nuvem sem permissão)."),
    ]),
    ("Teste", [
        ("modo_teste", "Modo teste", "Tempos curtos: travessuras e emoções acontecem em segundos."),
        ("mostrar_emocao", "Mostrar nome da emoção", "Texto pequeno embaixo dele (só no modo teste)."),
    ]),
]


def permissoes_validas(novo):
    return {k: v for k, v in novo.items()
            if k in DEFAULT_PERMISSIONS and type(v) is type(DEFAULT_PERMISSIONS[k])}


def load_permissions(paths):
    perms = dict(DEFAULT_PERMISSIONS)
    saved = read_json(paths.permissions, default=None)
    if isinstance(saved, dict):
        perms.update(permissoes_validas(saved))
    return perms


def save_permissions(paths, perms):
    write_json(paths.permissions, perms, indent=1)


PROFILES = {
    "teste": {
        "mischief_interval": (20.0, 45.0),
        "max_objects": 3,
        "emotion_tau": 1.5,
        "emotion_dwell": 0.6,
        "roam_interval": (2.0, 5.0),
        "drama_window": 15.0,
        "drama_count": 3,
        "away_after": 10.0,
        "righting_after": 0.8,
        "learn_rate": 0.004,
        "cond_rate": 0.12,
        "energy_span": 300.0,
        "sleep_recover": 60.0,
        "stim_decay": 40.0,
        "contact_span": 120.0,
        "episode_ok": 45.0,
        "episode_window": 15.0,
        "dismiss_patience": 30.0,
        "explore": 0.25,
        "grievance_up": 45.0,
        "grievance_down": 420.0,
        "stage_up": [0.12, 0.4, 0.68, 1.0],
        "stage_dwell": 20.0,
        "sad_up": 30.0,
        "sad_down": 120.0,
        "sad_stage_up": [0.2, 0.5, 0.8, 1.0],
        "stage_hyst": 0.06,
    },
    "normal": {
        "mischief_interval": (300.0, 900.0),
        "max_objects": 3,
        "emotion_tau": 5.0,
        "emotion_dwell": 1.5,
        "roam_interval": (2.2, 5.5),
        "drama_window": 15.0,
        "drama_count": 3,
        "away_after": 60.0,
        "righting_after": 1.2,
        "learn_rate": 0.001,
        "cond_rate": 0.03,
        "energy_span": 3 * 3600.0,
        "sleep_recover": 20 * 60.0,
        "stim_decay": 240.0,
        "contact_span": 40 * 60.0,
        "episode_ok": 300.0,
        "episode_window": 30.0,
        "dismiss_patience": 60.0,
        "explore": 0.1,
        "grievance_up": 1800.0,
        "grievance_down": 3600.0,
        "stage_up": [0.25, 0.5, 0.75, 1.0],
        "stage_dwell": 120.0,
        "sad_up": 2400.0,
        "sad_down": 1800.0,
        "sad_stage_up": [0.25, 0.5, 0.75, 1.0],
        "stage_hyst": 0.12,
    },
}


def check_assets(conteudo):
    warnings = []
    pasta = _relativo(conteudo.proprio)
    if not conteudo.memes.exists():
        warnings.append(f"sem pasta memes/ em {pasta} nem em assets/comum/: sem memes")
    elif not any(list_images(conteudo.memes / e) for e in EMOTIONS):
        warnings.append(f"a pasta {_relativo(conteudo.memes)} está vazia: sem memes")
    if not conteudo.notes.exists():
        warnings.append(f"sem recadinhos.txt em {pasta}: sem post-its")
    if not conteudo.signs.exists():
        warnings.append(f"sem cartazes.txt em {pasta}: usando frases neutras")
    return warnings


def _relativo(caminho):
    return "/".join(caminho.parts[-2:]) + "/"


def profile(perms):
    return PROFILES["teste" if perms.get("modo_teste") else "normal"]


def _load_version() -> str:
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "VERSION")
    here = Path(__file__).resolve()
    for idx in (1, 2, 3):
        if idx < len(here.parents):
            candidates.append(here.parents[idx] / "VERSION")
    for cand in candidates:
        try:
            if cand.is_file():
                val = cand.read_text(encoding="utf-8").strip()
                if val:
                    return val
        except OSError:
            continue
    return "5.0.0"


APP_NOME = "Pestinha"
APP_VERSAO = _load_version()
PET_PADRAO = "bryan"

DEFAULT_PET = {
    "nome": None,
    "seed": 7,
    "brincadeira": {"bola": 1.0, "arremesso": 0.6, "postit": 0.5},
    "temperamento": {},
    "reacao_notebook": "bravo",
}


def list_pets(paths):
    found = set()
    for folder in (paths.pets, paths.custom_pets):
        if folder.exists():
            for p in folder.glob("*.json"):
                if pet_id_valido(p.stem):
                    found.add(p.stem)
    names = sorted(found)
    return names or [PET_PADRAO]


def escolher_pet(paths, pedido):
    pets = list_pets(paths)
    if pedido in pets:
        return pedido
    return PET_PADRAO if PET_PADRAO in pets else pets[0]


def _numero_ok(valor, minimo=0.0):
    return (type(valor) in (int, float) and valor == valor and valor not in (float("inf"),)
            and valor >= minimo)


def _pet_valido(saved):
    out = {}
    if isinstance(saved.get("nome"), str) and saved["nome"].strip():
        out["nome"] = saved["nome"]
    if type(saved.get("seed")) is int and saved["seed"] >= 0:
        out["seed"] = saved["seed"]
    brinc = saved.get("brincadeira")
    if isinstance(brinc, dict) and all(isinstance(k, str) and _numero_ok(v) for k, v in brinc.items()):
        out["brincadeira"] = dict(brinc)
    temp = saved.get("temperamento")
    if isinstance(temp, dict) and all(isinstance(k, str) and _numero_ok(v) for k, v in temp.items()):
        out["temperamento"] = dict(temp)
    if saved.get("reacao_notebook") in ("bravo", "triste"):
        out["reacao_notebook"] = saved["reacao_notebook"]
    if isinstance(saved.get("aparencia"), dict):
        out["aparencia"] = dict(saved["aparencia"])
    return out


def load_pet(paths, name):
    pet = dict(DEFAULT_PET)
    saved = read_json(paths.definicao(name), default=None)
    if isinstance(saved, dict):
        pet.update(_pet_valido(saved))
    pet["id"] = name
    if not pet["nome"]:
        pet["nome"] = name.capitalize()
    return pet


def list_images(folder):
    if not folder.exists():
        return []
    return [p for p in folder.iterdir() if p.suffix.lower() in IMAGE_EXT]


def meme_for(memes_dir, emotion):
    own = list_images(memes_dir / emotion)
    if own:
        return random.choice(own)
    every = [img for e in EMOTIONS for img in list_images(memes_dir / e)]
    return random.choice(every) if every else None


def random_photo(fotos_dir):
    photos = list_images(fotos_dir)
    return random.choice(photos) if photos else None


class Notes:

    def __init__(self, path):
        self.path = path
        self.mtime = None
        self.lines = []
        self.last = None

    def _reload(self):
        try:
            mtime = self.path.stat().st_mtime
        except OSError:
            self.lines = []
            return
        if mtime == self.mtime:
            return
        self.mtime = mtime
        self.lines = [
            line.strip() for line in read_lines(self.path)
            if line.strip() and not line.lstrip().startswith("#")
        ]

    def has_lines(self):
        self._reload()
        return bool(self.lines)

    def pick(self):
        self._reload()
        if not self.lines:
            return None
        options = [l for l in self.lines if l != self.last] or self.lines
        self.last = random.choice(options)
        return self.last
