COOLDOWN_CUTUCADA = 0.25
TEMPO_MAX_CUTUCADA_MS = 350
DISTANCIA_INICIO_ARRASTE = 5
VELOCIDADE_ARREMESSO = 700
JANELA_CARINHO = 1.2
TROCAS_CARINHO = 3
DESLOCAMENTO_CARINHO = 60
DURACAO_CARINHO = 0.4

BATIDA_FORTE = 1500
BATIDA_TONTA = 2000
DURACAO_TONTURA = 1.6
INTERVALO_BATIDA = 0.6
ATIVIDADE_MINIMA_VOO = 4.0
SILENCIO_MOUSE = 0.4

ESPERA_MEDIDA_CUTUCADA = 0.5
HZ_RESPOSTA_CHEIA = 6.0
RESPOSTA_MINIMA = 0.12
RECOMPENSA_CARINHO = 1.0
PUNICAO_DISPENSA = -0.6
DISPENSA_RAPIDA = 3.0
PENALIDADE_DISPENSA = 1.0

GRAVIDADE = 2200.0
QUICA = 0.35
ATRITO_CHAO = 6.0
ARRASTO_AR = 0.15
ARRASTO_GIRO_AR = 0.8
MOLA_ENDIREITAR = 60.0
AMORTECIMENTO_ENDIREITAR = 9.0
GIRO_MAXIMO = 1000.0
BOTOES_JANELA = 150

RAIO_BOLINHA = 18
PERTO_BOLINHA = 170
LONGE_BOLINHA = 420
MEMORIA_SOLTURA = 4.0
REPOUSO_BATIDA = 0.45
INTERVALO_CURSOR = 0.25

ALCANCE_BRINCADEIRA = 240
TEMPO_VOO_ARREMESSO = 0.7
INTERVALO_BRINCADEIRA = (2.5, 5.0)
INTERVALO_PAPEL = 0.45

LIMITES_ESTAGIO = [0.25, 0.5, 0.75, 1.0]
HISTERESE = 0.12
INSATISFACAO_MAXIMA = 1.3
ALIVIO_CARINHO = 0.3
REPRESSAO = 0.15
CRESCIMENTO_BANDEIRA = 0.25
ESCALA_MAXIMA = 2.0
TEMPO_CARTAZ_FIM = 3.5

TAMANHO_MEME = 230
TAMANHO_MEME_CANTO = 120

TAMANHO_JANELA_FOGOS = 420
TEMPO_FOGUETE = 0.55
GRAVIDADE_FOGOS = 260.0
VIDA_PARTICULA = 1.8
ESPERA_FOGOS = 40.0
EUFORIA_MAXIMA = 1.5

FOCO_MAXIMO_HZ = 6.0
FRACAO_ESCONDIDA_NOTEBOOK = 0.45
ALCANCE_NOTEBOOK = 300
INSATISFACAO_NOTEBOOK = 0.35
PEDIDO_VALIDADE_S = 60.0
JANELA_PEDIDOS_S = 900.0

FELIZ_APOS_CARINHO = 1.5

LIMIAR_SENTAR_HZ = 6.0
LIMIAR_LEVANTAR_HZ = 3.0
LIMIAR_FUGA_HZ = 2.0
CARGA_FUGA_HZ_S = 300.0
LIMIAR_CANTO_HZ = 3.0
GANHO_TRAVESSURA = 0.002
GANHO_CARTAZ = 0.5
GANHO_PAPEL = 0.05

LADO_JANELA_PET = 200
ZZZ_QUANTIDADE = 3
ZZZ_PERIODO = 2.4


_LIMITES = {
    "COOLDOWN_CUTUCADA": (float, 0.0, 5.0),
    "TEMPO_MAX_CUTUCADA_MS": (int, 50, 2000),
    "DISTANCIA_INICIO_ARRASTE": (int, 0, 100),
    "VELOCIDADE_ARREMESSO": (float, 100.0, 5000.0),
    "JANELA_CARINHO": (float, 0.1, 10.0),
    "TROCAS_CARINHO": (int, 1, 20),
    "DESLOCAMENTO_CARINHO": (float, 0.0, 1000.0),
    "DURACAO_CARINHO": (float, 0.0, 10.0),
    "BATIDA_FORTE": (float, 100.0, 10000.0),
    "BATIDA_TONTA": (float, 100.0, 10000.0),
    "DURACAO_TONTURA": (float, 0.0, 10.0),
    "INTERVALO_BATIDA": (float, 0.0, 10.0),
    "ATIVIDADE_MINIMA_VOO": (float, 0.0, 100.0),
    "SILENCIO_MOUSE": (float, 0.0, 10.0),
    "ESPERA_MEDIDA_CUTUCADA": (float, 0.0, 5.0),
    "HZ_RESPOSTA_CHEIA": (float, 0.1, 100.0),
    "RESPOSTA_MINIMA": (float, 0.0, 1.0),
    "RECOMPENSA_CARINHO": (float, 0.0, 10.0),
    "PUNICAO_DISPENSA": (float, -10.0, 0.0),
    "DISPENSA_RAPIDA": (float, 0.0, 60.0),
    "PENALIDADE_DISPENSA": (float, 0.0, 60.0),
    "GRAVIDADE": (float, 100.0, 100000.0),
    "QUICA": (float, 0.0, 1.0),
    "ATRITO_CHAO": (float, 0.0, 100.0),
    "ARRASTO_AR": (float, 0.0, 100.0),
    "ARRASTO_GIRO_AR": (float, 0.0, 100.0),
    "MOLA_ENDIREITAR": (float, 0.0, 10000.0),
    "AMORTECIMENTO_ENDIREITAR": (float, 0.0, 1000.0),
    "GIRO_MAXIMO": (float, 0.0, 100000.0),
    "BOTOES_JANELA": (int, 0, 1000),
    "RAIO_BOLINHA": (int, 4, 200),
    "PERTO_BOLINHA": (int, 1, 2000),
    "LONGE_BOLINHA": (int, 1, 5000),
    "MEMORIA_SOLTURA": (float, 0.0, 60.0),
    "REPOUSO_BATIDA": (float, 0.0, 1.0),
    "INTERVALO_CURSOR": (float, 0.0, 10.0),
    "ALCANCE_BRINCADEIRA": (int, 1, 5000),
    "TEMPO_VOO_ARREMESSO": (float, 0.05, 10.0),
    "INTERVALO_PAPEL": (float, 0.05, 60.0),
    "HISTERESE": (float, 0.0, 1.0),
    "INSATISFACAO_MAXIMA": (float, 0.1, 10.0),
    "ALIVIO_CARINHO": (float, 0.0, 10.0),
    "REPRESSAO": (float, 0.0, 10.0),
    "CRESCIMENTO_BANDEIRA": (float, 0.0, 10.0),
    "ESCALA_MAXIMA": (float, 1.0, 10.0),
    "TEMPO_CARTAZ_FIM": (float, 0.0, 60.0),
    "TAMANHO_MEME": (int, 16, 2000),
    "TAMANHO_MEME_CANTO": (int, 16, 2000),
    "TAMANHO_JANELA_FOGOS": (int, 100, 2000),
    "TEMPO_FOGUETE": (float, 0.05, 10.0),
    "GRAVIDADE_FOGOS": (float, 0.0, 100000.0),
    "VIDA_PARTICULA": (float, 0.05, 60.0),
    "ESPERA_FOGOS": (float, 0.0, 3600.0),
    "EUFORIA_MAXIMA": (float, 0.1, 10.0),
    "FOCO_MAXIMO_HZ": (float, 0.1, 500.0),
    "FRACAO_ESCONDIDA_NOTEBOOK": (float, 0.0, 0.9),
    "ALCANCE_NOTEBOOK": (int, 50, 2000),
    "INSATISFACAO_NOTEBOOK": (float, 0.0, 1.3),
    "PEDIDO_VALIDADE_S": (float, 1.0, 600.0),
    "JANELA_PEDIDOS_S": (float, 60.0, 86400.0),
    "FELIZ_APOS_CARINHO": (float, 0.0, 30.0),
    "LIMIAR_SENTAR_HZ": (float, 0.0, 200.0),
    "LIMIAR_LEVANTAR_HZ": (float, 0.0, 200.0),
    "LIMIAR_FUGA_HZ": (float, 0.0, 200.0),
    "CARGA_FUGA_HZ_S": (float, 0.1, 10000.0),
    "LIMIAR_CANTO_HZ": (float, 0.0, 200.0),
    "GANHO_TRAVESSURA": (float, 0.0, 1.0),
    "GANHO_CARTAZ": (float, 0.0, 1.0),
    "GANHO_PAPEL": (float, 0.0, 1.0),
    "LADO_JANELA_PET": (int, 100, 1000),
    "ZZZ_QUANTIDADE": (int, 0, 20),
    "ZZZ_PERIODO": (float, 0.1, 60.0),
}


def validar():
    erros = []
    atuais = globals()
    for nome, (tipo, minimo, maximo) in _LIMITES.items():
        valor = atuais.get(nome)
        if valor is None:
            erros.append(f"{nome}: falta o ajuste")
            continue
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            erros.append(f"{nome}: deveria ser número, veio {type(valor).__name__}")
            continue
        if tipo is int and not float(valor).is_integer():
            erros.append(f"{nome}: deveria ser inteiro, veio {valor}")
        if not (minimo <= valor <= maximo):
            erros.append(f"{nome}: {valor} está fora de [{minimo}, {maximo}]")
    for nome in ("INTERVALO_BRINCADEIRA",):
        par = atuais[nome]
        if not (isinstance(par, tuple) and len(par) == 2 and 0 < par[0] <= par[1] <= 600):
            erros.append(f"{nome}: deveria ser (mínimo, máximo) com 0 < mínimo <= máximo <= 600")
    limites = atuais["LIMITES_ESTAGIO"]
    if not (len(limites) == 4 and all(0 < a < b for a, b in zip(limites, limites[1:]))):
        erros.append("LIMITES_ESTAGIO: deveria ter 4 valores crescentes e positivos")
    if erros:
        raise ValueError("ajustes inválidos:\n  " + "\n  ".join(erros))


validar()
