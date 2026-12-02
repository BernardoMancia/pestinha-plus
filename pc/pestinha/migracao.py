import hashlib
import json
import os
import time
from dataclasses import dataclass, field

from .log import log
from .paths import pet_id_valido

ARQUIVOS_DE_MEMORIA = ["episodes.jsonl", "preferences.json", "drives.json", "protest.json",
                       "sad_protest.json", "conditioning.json", "castigo.json"]
SUFIXO_REDE = "_nervous.json"


@dataclass
class Resultado:
    ok: bool = True
    migrados: list = field(default_factory=list)
    conflitos: list = field(default_factory=list)
    erros: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    pets_concluidos: list = field(default_factory=list)

    def pet_ok(self, pet_id):
        return not any(p == pet_id for p, _a, _m in self.conflitos + self.erros)

    def resumo(self):
        por_motivo = {}
        for p, a, m in self.conflitos + self.erros:
            por_motivo.setdefault(m, []).append(f"{p}/{a}")
        return "; ".join(f"{', '.join(arquivos)}: {m}" if len(arquivos) <= 2
                         else f"{len(arquivos)} arquivos ({arquivos[0]}...): {m}"
                         for m, arquivos in por_motivo.items())


def _sem_nan(valor):
    raise ValueError(f"constante não permitida: {valor}")


def _ler_formato(nome, dados):
    texto = dados.decode("utf-8", errors="replace")
    if nome.endswith(".jsonl"):
        registros = []
        for linha in texto.splitlines():
            if not linha.strip():
                continue
            try:
                registros.append(json.loads(linha, parse_constant=_sem_nan))
            except ValueError:
                registros.append(("ilegível", linha))
        return registros
    try:
        return json.loads(texto, parse_constant=_sem_nan)
    except ValueError:
        return ("ilegível", texto)


def _ilegivel(nome, conteudo):
    if nome.endswith(".jsonl"):
        return any(isinstance(r, tuple) and r[0] == "ilegível" for r in conteudo)
    return isinstance(conteudo, tuple) and conteudo[0] == "ilegível"


def _gravar_atomico(destino, dados):
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(f".{destino.name}.tmp")
    with open(tmp, "wb") as f:
        f.write(dados)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, destino)


def _mover_para_legado(origem, pasta_legado):
    pasta_legado.mkdir(parents=True, exist_ok=True)
    alvo = pasta_legado / origem.name
    n = 2
    while alvo.exists():
        alvo = pasta_legado / f"{origem.stem}.{n}{origem.suffix}"
        n += 1
    os.replace(origem, alvo)
    return alvo


def fontes_antigas(paths, dono):
    fontes = {}
    if not paths.memory.exists():
        return fontes
    for nome in ARQUIVOS_DE_MEMORIA:
        origem = paths.memory / nome
        if origem.is_file():
            fontes.setdefault(dono, []).append((origem, nome))
    for origem in sorted(paths.memory.glob(f"*{SUFIXO_REDE}")):
        pet_id = origem.name[: -len(SUFIXO_REDE)]
        if origem.is_file() and pet_id_valido(pet_id):
            fontes.setdefault(pet_id, []).append((origem, "nervous.json"))
    return fontes


def migrar(paths, dono):
    resultado = Resultado()
    for pet_id, lista in fontes_antigas(paths, dono).items():
        _migrar_pet(paths, pet_id, lista, resultado)
    resultado.ok = not (resultado.conflitos or resultado.erros)
    if resultado.migrados or not resultado.ok:
        log(f"[migração] {len(resultado.migrados)} arquivo(s) validados; pets concluídos: "
            f"{resultado.pets_concluidos or 'nenhum'}" + ("" if resultado.ok else f"; PENDENTE: {resultado.resumo()}"))
    return resultado


def _migrar_pet(paths, pet_id, lista, resultado):
    destino = paths.pet(pet_id)
    hashes = {}
    falhou = False
    for origem, nome in lista:
        alvo = destino.base / nome
        try:
            dados = origem.read_bytes()
            if alvo.exists():
                if alvo.read_bytes() != dados:
                    resultado.conflitos.append((pet_id, nome, "o destino já existe com outro conteúdo"))
                    falhou = True
                    continue
            else:
                _gravar_atomico(alvo, dados)
            copia = alvo.read_bytes()
            lido_origem, lido_copia = _ler_formato(nome, dados), _ler_formato(nome, copia)
            if copia != dados or lido_origem != lido_copia:
                resultado.erros.append((pet_id, nome, "a cópia não confere com a origem"))
                falhou = True
                continue
            if _ilegivel(nome, lido_origem):
                resultado.avisos.append((pet_id, nome, "já estava ilegível na origem (copiado igual)"))
            hashes[nome] = hashlib.sha256(dados).hexdigest()
            resultado.migrados.append((pet_id, nome))
        except OSError as erro:
            resultado.erros.append((pet_id, nome, f"{type(erro).__name__}: {erro}"))
            falhou = True
    if falhou:
        return
    try:
        for origem, _nome in lista:
            if origem.exists():
                _mover_para_legado(origem, paths.legado / pet_id)
        conteudo = {"versao": 1, "quando": time.strftime("%Y-%m-%dT%H:%M:%S"), "arquivos": hashes}
        _gravar_atomico(destino.marcador, json.dumps(conteudo, ensure_ascii=False, indent=1).encode("utf-8"))
        resultado.pets_concluidos.append(pet_id)
    except OSError as erro:
        resultado.erros.append((pet_id, "(legado/marcador)", f"{type(erro).__name__}: {erro}"))


def restaurar(paths, pet_id):
    pasta = paths.legado / pet_id
    devolvidos = []
    if pasta.exists():
        for arquivo in sorted(pasta.iterdir()):
            alvo = paths.memory / arquivo.name
            if arquivo.is_file() and not alvo.exists():
                os.replace(arquivo, alvo)
                devolvidos.append(alvo.name)
    marcador = paths.pet(pet_id).marcador
    if marcador.exists():
        os.replace(marcador, marcador.with_name(".migrado.desfeito"))
    return devolvidos
