# Pestinha+ Desktop (`v3.2.0`)

Companheiro virtual interativo de área de trabalho com **Super Cérebro Neural LIF v4**, mobilidade turbinada (`Calmo / Ativo / Hiperativo`), equipamento **Jetpack Voador**, ícones vetoriais HD, portal QR criptografado com sincronização 2 vias PC ↔ Android, WinRT GSMTC nativo sem travamentos e arquitetura modular em `pestinha/services/` + `pestinha/ui/plus_hub/`.

---

## Principais Recursos (`v3.2.0`)

| Recurso | Como funciona |
|---|---|
| **Portal QR Criptografado & Sync 2 Vias** | Gera QR Code ISO no PC para o app Android escanear com a câmera e **Puxar o pet** ou **Sincronizar em 2 Vias** (`POST /sync`), com criptografia `v2` (`PBKDF2-HMAC-SHA256` + CTR + Encrypt-then-MAC), desafio-resposta sem PIN em texto puro e validação estrita de LAN. |
| **Ícones Vetoriais HD** | Mais de 50 ícones `QPainter` HiDPI em cache (`ui/icons.py`), sensíveis ao tema claro/escuro, aplicados nas 9 abas da Central, botões, menu de contexto e bandeja. |
| **Zero Travamentos (Anti-Freeze)** | WinRT GSMTC nativo in-process + `MMDeviceEnumerator` persistente (zero PowerShell filho), overlay único click-through para papéis, cache de máscara BFS no `pet_art`, `save_async()` em thread dedicada e FPS adaptativo (`16ms` ativo ↔ `50ms` ocioso). |
| **Arquitetura Modular** | Serviços dedicados em `pestinha/services/` (`FocusTimerService` mantém Pomodoro ativo mesmo fechando a Central, `ScreenService`, `WindowRegistryService`, `PersistenceService`, `MediaVisionService`) e `PlusHubDialog` dividido em abas com atualização lazy em `pestinha/ui/plus_hub/`. |
| **Mobilidade Turbinada + Jetpack Voador** | Ritmos **Calmo / Ativo / Hiperativo** percorrendo toda a largura de cada tela em múltiplos monitores + **Jetpack Voador** (17º acessório funcional com voo autônomo/manual, combustível, chamas e partículas). |
| **Sobreposição `TOPMOST` + Espiadinha** | Watchdog Win32 64-bit mantém o pet sempre na frente das janelas; `tela_cheia()` ignora falsos positivos do Focus Assist; espiadinha atrás de janelas dura `8–15s` e congela o corpo enquanto escondido. |
| **Super Cérebro LIF v4** | **1.340 neurônios**, **77 pools**, **121.451 sinapses** e **358 vias plásticas** (`< 2 ms/frame`). Veja [`docs/REDE_NEURAL.md`](docs/REDE_NEURAL.md). |
| **Segurança & Privacidade** | Gemini API key cifrada com **Windows DPAPI**; `enviar_memorias_nuvem=False` por padrão; visão da tela bloqueia captura se **qualquer janela visível** no monitor for sensível; títulos sensíveis filtrados no classificador de mídia. |

---

## Requisitos e Execução

- **Windows 10 ou 11** (Python 3.11+).
- Dependências travadas em [`requirements.lock`](requirements.lock) e especificadas em [`requirements.txt`](requirements.txt).

```powershell
pip install -r requirements.txt
python main.py --direto
```

### Executável Único Portátil (`PestinhaPlus_v3.2.0.exe`)

Use o script oficial versionado na raiz (lê [`../VERSION`](../VERSION), valida o núcleo compartilhado, compila [`PestinhaPlus.spec`](PestinhaPlus.spec) e verifica o arquivo PyInstaller):

```powershell
..\tools\build_exe.ps1
```

- **Memória persistente:** `%LOCALAPPDATA%\PestinhaPlus\memory\` (com migração automática de `memory/` antiga e proteção atômica contra corrupção).

---

## Testes Automatizados

```powershell
pip install -r requirements-dev.txt
python -m pyflakes pestinha tests main.py
$env:QT_QPA_PLATFORM='offscreen'
python -m pytest -q
```

## Privacidade e Licença

- Política completa: [`../PRIVACIDADE.md`](../PRIVACIDADE.md)
- Histórico de versões: [`../CHANGELOG.md`](../CHANGELOG.md)
- Licença: [GNU GPL-3.0-or-later](../LICENSE)
