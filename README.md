# Pestinha+ (`v3.0.0`) — PC & Android

Edição evoluída e independente baseada em [duOCELOT/pestinha-duOCELOT](https://github.com/duOCELOT/pestinha-duOCELOT) e [mille-okws/pestinha](https://github.com/mille-okws/pestinha), sob licença **GNU GPL-3.0-or-later**.

## Estrutura do Repositório

- **[`pc/`](pc/)** — Aplicativo Desktop (`PestinhaPlus_v3.0.0.exe` único sem subpastas) em Python 3.11+ / PySide6 com Super Cérebro LIF v4, audição de todas as saídas de áudio, identificação de mídia, visão híbrida da tela, interação com cursor, espiadinha atrás de janelas e suporte a múltiplos monitores.
- **[`android/`](android/)** — Aplicativo Android nativo (`org.pestinha.plus`, `versionCode 300`, instalável lado a lado com o Pestinha original `org.pestinha.android`), com Java/Canvas HD otimizado + núcleo Python LIF v4 via Chaquopy (`arm64-v8a`, `armeabi-v7a`, `x86_64`).

## Destaques da Versão `v3.0.0`

- **Super Cérebro Neural LIF v4 + Evolução Contínua Única (PC & Android):**
  - Rede neural pulsada expandida para **1.340 neurônios**, **77 pools**, **121.451 sinapses** e **358 vias plásticas**, rodando em `< 2 ms/frame`.
  - **CognitiveBrain v4**: memória musical (`favorite_tracks`), memórias episódicas de vida (`life_memories`), absorção de gírias/vocabulário (`learned_slang`), hábitos comportamentais (`habit_scores`), **DNA de personalidade único**, QI sem teto artificial (*Mente Singular*, *Consciência Única*), consolidação automática a cada 10 minutos + ciclo do sono, e **auto-save atômico a cada 30s com recuperação automática via `.bak`**.
- **Audição de Todas as Saídas + Identificação de Mídia com Balão Flutuante (PC):**
  - Monitora todas as saídas de áudio ativas do Windows via Core Audio (`IAudioMeterInformation`) sem gravar áudio nem usar microfone.
  - Identifica **músicas** (título + artista via Windows GSMTC + WASAPI por sessão), **vídeos do YouTube**, **áudios do WhatsApp** e **áudios do Telegram** (App e Web) com reações diferentes por duração (`< 12s`, `15s+`, `45s+`, `2 min+` "podcast") e chamadas de voz, comentando no balão translúcido acima do pet.
- **Visão Híbrida da Tela com Privacidade Estrita (PC):**
  - Análise local leve sempre disponível (brilho, saturação, mudança de cena, app/título) + **Visão Multimodal com IA** (`Gemini Vision` / `Ollama Vision`) 100% opcional (desligada por padrão).
  - **Bloqueio automático de privacidade** impede captura ou análise em janelas de bancos, gerenciadores de senhas (`1Password`, `Bitwarden`, `KeePass`), abas anônimas/InPrivate, telas de login, 2FA, Pix, checkout ou arquivos `.env`.
- **Interação Ocasional com o Cursor do Mouse (PC):**
  - Reações visuais lúdicas (pulo no zigue-zague rápido, patinha/boop no ponteiro, perseguição de cursor).
  - Brincadeira suave opcional com o cursor real (**opt-in**, desligada por padrão) protegida por múltiplas travas: só atua com mouse parado `>= 1.2s`, sem digitação/cliques, fora de jogos/tela cheia e com cooldown `>= 65s`.
- **Sobreposição Dinâmica de Janelas — Modo "Espiadinha" (PC):**
  - O pet pode deslizar para **trás da janela ativa** (via Win32 `SetWindowPos`) deixando os olhinhos espiando na borda quando fica tímido/assustado/triste/em Modo Ninja ou pelo motor neural `HIDE_BEHIND`, voltando suavemente para frente quando o humor melhora, o mouse chega perto ou manualmente pelo menu/Central.
- **Executável Único Portátil (`PestinhaPlus_v3.0.0.exe` — Zero Subpastas):**
  - Todos os assets HD e personagens vão embutidos no próprio `.exe` (`--onefile --windowed`). Memórias e pets customizados ficam salvos de forma persistente em `%LOCALAPPDATA%\PestinhaPlus\memory` (com migração automática de `memory/` antiga ao lado do `.exe`).
- **Arte HD Detalhada + 16 Camadas Intercambiáveis Sombreadas (PC & Android):**
  - Todos os 5 personagens nativos (*Bryan, Jorge, Mimir, Luna, Presidente*) com arte HD transparente e olhos animados sincronizados tanto no PC quanto no Android.
  - Todos os 16 acessórios separados em camadas intercambiáveis com sombreamento e degradê sobre o corpo HD base (sem regressão para desenho plano).
  - Otimização de RAM no Android (`inSampleSize` + sprites `<= 256px`, cache total `< 3 MB`) e FPS adaptativo para economia de bateria.
- **Estilingue Transparente HD + Mini-Games (PC & Android):**
  - Estilingue transparente jogável sobre a área de trabalho/apps com arte HD, trajetória pontilhada, faíscas de impacto e recordes, além de Quebra-blocos transparente, Caça-Bugs, Jokenpô Trapaceiro e Quiz/Reflexo.
- **Modelos Locais Leves (Opt-in):**
  - Perfis pré-configurados (`qwen2.5:0.5b`, `qwen2.5:1.5b`, `llama3.2:1b`, `gemma2:2b`, `moondream`, `llava-phi3`) com detecção automática de servidor Ollama/LM Studio local e medição de latência (`ms`).
- **Múltiplos Monitores (PC) + Teletransporte Wi-Fi Local PC ↔ Android + Modo Duo + Pet Studio + Backup Unificado v2.**

## Licença

[GNU General Public License v3.0 or later (GPL-3.0-or-later)](android/LICENSE).
