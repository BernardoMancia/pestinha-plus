# Pestinha+ Desktop (`v3.1.1`)

Companheiro virtual interativo de área de trabalho com **Super Cérebro Neural LIF v4**, mobilidade turbinada (`Calmo / Ativo / Hiperativo`), equipamento **Jetpack Voador**, evolução contínua única, arte detalhada em HD, múltiplos monitores, audição de todas as saídas de áudio, identificação de mídia, visão híbrida da tela, interação com cursor e sobreposição `TOPMOST` com espiadinha temporária.

---

## Principais Recursos (`v3.1.1`)

| Recurso | Como funciona |
|---|---|
| **Mobilidade Turbinada (Tela Inteira)** | 3 ritmos configuráveis (**Calmo**, **Ativo** padrão e **Hiperativo**): o pet completa cada caminhada de ponta a ponta da tela (sem ping-pong na divisa entre monitores), explora todo o monitor atual antes de trocar de tela, sobe em barras de janelas e dá pulinhos naturais. |
| **Jetpack Voador 🚀** | 17º acessório já liberado desde o início: propulsores duplos HD sombreados com chamas animadas, fumaça e som retrô. Voa sozinho em rajadas de `3–9s` (com combustível recarregável no chão) ou sob comando (**"Voar com Jetpack Agora!"**), cruzando telas pelo ar e pousando suavemente. |
| **Sobreposição `TOPMOST` + Espiadinha Temporária** | Permanece sempre na frente das janelas normais (watchdog Win32 64 bits de `WS_EX_TOPMOST`). Só se esconde atrás de uma janela ocasionalmente (cooldown `90–120s`) por **`8–15s`**, voltando automaticamente para a frente. |
| **Super Cérebro LIF v4** | **1.340 neurônios**, **77 pools**, **121.451 sinapses** e **358 vias plásticas** (`< 2 ms/frame`). Evolui automaticamente a cada 10 min e durante o sono, salvando a cada 30s com backup atômico `.bak`. |
| **Personalidade Única (`CognitiveBrain v4`)** | Aprende músicas favoritas, vídeos assistidos, gírias do usuário, hábitos comportamentais, fatos pessoais, truques ensináveis e gera um **DNA evolutivo** próprio. |
| **Arte HD + 17 Acessórios em Camadas** | Arte detalhada com transparência e olhos animados para os 5 personagens nativos (*Bryan, Jorge, Mimir, Luna, Presidente*) + 17 acessórios combináveis (incluindo **Jetpack Voador**) com sombreamento e degradê sobre o corpo HD. |
| **Múltiplos Monitores** | Atravessa de um monitor para outro andando, pulando degraus, sendo arrastado, via portal ou no Modo Duo. |
| **Audição Global + Identificação de Mídia** | Ouve o nível/ritmo de **todas as saídas de áudio do Windows** (Core Audio, sem microfone/gravação) e identifica **músicas** (título + artista), **vídeos do YouTube**, **áudios de WhatsApp** e **Telegram** (com reações por duração até modo "podcast") exibindo balões flutuantes acima do pet. |
| **Visão Híbrida da Tela** | Análise local leve de brilho/saturação/mudança de cena + visão multimodal opcional (`Gemini Vision` / `Ollama Vision`). Bloqueia automaticamente bancos, gerenciadores de senha, abas anônimas/InPrivate, 2FA, Pix e `.env`. |
| **Interação com o Cursor** | Reage a movimentos rápidos do mouse, dá boop/patinha visual e possui brincadeira suave opcional com o cursor real (**desligada por padrão**, só atua com mouse parado `>= 1.2s`, nunca digitando/jogando). |
| **Espiadinha Atrás de Janelas** | Usa Z-order dinâmico (Win32) para se esconder atrás da janela ativa deixando só os olhinhos espiando conforme o humor, Modo Ninja ou comando manual — volta para frente quando você aproxima o cursor ou o humor melhora. |
| **Mini-Games & Comédia** | **Estilingue Transparente HD**, **Quebra-blocos Transparente**, **Caça-Bugs**, **Jokenpô Trapaceiro**, **Quiz/Reflexo**, Roleta da Zueira, Show de Dança, Modo Ninja e Drama de Novela. |
| **Modelos Locais Leves (Opt-in)** | Suporte opcional a **Ollama / LM Studio** (`qwen2.5:0.5b`, `qwen2.5:1.5b`, `llama3.2:1b`, `gemma2:2b`, `moondream`, `llava-phi3`) com autodescoberta e benchmark de latência em milissegundos. |
| **Teletransporte PC ↔ Android** | Envie ou sincronize seu pet (memória + visual + XP) pela rede Wi-Fi local usando PIN de 6 dígitos e QR Code, sem nuvem. |

---

## Requisitos e Instalação

- **Windows 10 ou 11** (recursos completos de áudio, mídia, Z-order e multi-monitor); macOS e Linux X11 suportados no núcleo desktop.
- **Python 3.11+** (para executar a partir do código-fonte).

```bash
pip install -r requirements.txt
python main.py --direto
```

### Executável Único Portátil (`PestinhaPlus_v3.1.1.exe`)

A partir da `v3.0.0`, o executável gerado é **1 único arquivo `.exe` completamente independente (sem subpastas `assets/` ou `pets/` ao lado)**:

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed `
  --icon assets\comum\pestinha.ico `
  --name PestinhaPlus_v3.1.1 `
  --add-data "assets;assets" `
  --add-data "pets;pets" `
  --collect-submodules pestinha `
  --hidden-import win32gui --hidden-import win32con --hidden-import win32api --hidden-import win32process --hidden-import psutil `
  main.py
```

- **Onde ficam salvas as memórias no `.exe` único:** `%LOCALAPPDATA%\PestinhaPlus\memory\` (e pets criados no Pet Studio em `%LOCALAPPDATA%\PestinhaPlus\memory\custom_pets\`). Se existir uma pasta `memory/` antiga ao lado do `.exe`, ela é migrada automaticamente na primeira abertura.
- **Nota sobre Windows 11 Smart App Control:** executáveis PyInstaller locais não possuem certificado comercial EV; em máquinas com *Controle Inteligente de Aplicativos* ativo, utilize o atalho assinado `Pestinha+.lnk` (que invoca o `pythonw.exe` assinado pela *Python Software Foundation* sem janela de console).

---

## Como Interagir

| Gesto / Atalho | Ação |
|---|---|
| Clique rápido | Cutucada |
| Passar o mouse sobre o pet | Carinho (dispara dopamina e partículas de coração) |
| Arrastar e soltar / jogar | Move entre monitores ou arremessa com física |
| Rodinha do mouse | Gira o pet |
| Botão direito | Menu completo: Central Pestinha+, Estilingue HD, Quebra-blocos, Caça-Bugs, Espiadinha atrás da janela, Olhar Tela, Comentar Mídia, Múltiplos Monitores, Modo Duo, Configurações |
| `Ctrl + Alt + Shift + B` | Atalho de pânico (oculta e pausa tudo imediatamente) |

---

## Privacidade & Segurança

- **100% local por padrão:** nenhuma dado sai do computador a menos que o usuário configure explicitamente uma chave Gemini API ou um servidor local (Ollama/LM Studio).
- **Audição sem gravação:** lê apenas o medidor de pico RMS das saídas de reprodução (`IAudioMeterInformation`) e metadados públicos de mídia do Windows (GSMTC). **Nunca usa microfone nem grava áudio.**
- **Filtro de privacidade na visão de tela:** bloqueia automaticamente captura/análise quando a janela ativa contém palavras-chave sensíveis (bancos, carteiras, `1Password`, `Bitwarden`, `KeePass`, navegação anônima/InPrivate, login, senha, 2FA, Pix, checkout, `.env`).
- **Auto-save resiliente:** gravação atômica (`.tmp` -> troca atômica + cópia `.bak`), garantindo recuperação automática em caso de queda de energia.

---

## Testes Automatizados

```bash
pip install -r requirements-dev.txt
python -m pyflakes pestinha tests main.py
python -m pytest -q
```

Todos os testes rodam em modo headless (`QT_QPA_PLATFORM=offscreen`), cobrindo rede neural LIF v4, evolução cognitiva, classificador de mídia, bloqueio de privacidade da visão, travas de segurança do cursor, Z-order/espiadinha, arte HD, modo empacotado `--onefile`, múltiplos monitores e audição de todas as saídas.

## Licença

[GNU General Public License v3.0 or later (GPL-3.0-or-later)](LICENSE).
