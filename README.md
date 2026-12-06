# Pestinha+ (`v3.2.0`) — PC & Android

Edição evoluída e independente baseada em [duOCELOT/pestinha-duOCELOT](https://github.com/duOCELOT/pestinha-duOCELOT) e [mille-okws/pestinha](https://github.com/mille-okws/pestinha), sob licença **[GNU GPL-3.0-or-later](LICENSE)**.

- **Versão única:** [`VERSION`](VERSION) (`3.2.0`)
- **Privacidade & Segurança:** [`PRIVACIDADE.md`](PRIVACIDADE.md)
- **Histórico completo:** [`CHANGELOG.md`](CHANGELOG.md)

## Estrutura do Repositório

- **[`pc/`](pc/)** — Aplicativo Desktop (`PestinhaPlus_v3.2.0.exe` único sem subpastas, spec em `pc/PestinhaPlus.spec`) em Python 3.11+ / PySide6 com serviços modulares (`pestinha/services/`), Central em abas lazy (`pestinha/ui/plus_hub/`), Super Cérebro LIF v4, ícones vetoriais HD, WinRT GSMTC nativo sem PowerShell, portal QR criptografado com sync 2 vias e Jetpack Voador.
- **[`android/`](android/)** — Aplicativo Android nativo (`org.pestinha.plus`, `versionCode 30200+`) compilado com **Gradle 9.1.0 + AGP 9.0.1 + Chaquopy 17.2.0** em 4 flavors de ABI (`universal`, `arm64-v8a`, `armeabi-v7a`, `x86_64`), com `PetView` acelerado por GPU, leitor nativo de QR Code (`Camera2` + ZXing `3.5.3`) para puxar/sincronizar com o PC, `AndroidKeyStore` AES-256-GCM e registro single-writer em Python.
- **[`tools/`](tools/)** — Ferramentas versionadas de build e integridade (`tools/sync_shared_core.py --check` a partir de `shared-core.txt` e `tools/build_exe.ps1`).
- **[`docs/ci-templates/`](docs/ci-templates/)** — Templates prontos de GitHub Actions (`shared-core-drift.yml`, `pc-tests.yml`, `android.yml`) para ativação em `.github/workflows/`.

## Destaques da Versão `v3.2.0`

- **Portal QR Criptografado + Leitor de Câmera Android + Sync 2 Vias (Wi-Fi Local):**
  - Escaneie o QR Code exibido no PC direto pelo app Android (`Camera2` + ZXing) para **Puxar o pet do PC** ou **Sincronizar em 2 Vias** (`POST /sync` + mesclagem sem perda de XP, conquistas, memórias e cérebro).
  - Protocolo cifrado `v2` (`PBKDF2-HMAC-SHA256` + `HMAC-SHA256 CTR` + `Encrypt-then-MAC`), desafio-resposta sem PIN em texto puro, proteção anti-replay e validação estrita de LAN `RFC1918` + porta `45820–45890`.
- **Sistema Completo de Ícones Vetoriais HD (PC & Android):**
  - 50+ ícones vetoriais `QPainter` em cache no PC (todas as 9 abas da Central, menu rápido e bandeja) e 42 ícones vetoriais em cache no Android (`ActionIcon` + `Design.iconButton`/`fold`).
- **Fim de Travamentos e Micro-Engasgos (PC & Android):**
  - **PC:** WinRT GSMTC nativo in-process + `MMDeviceEnumerator` persistente (zero subprocessos PowerShell), overlay único click-through para bolinhas de papel, cache de máscara BFS no `pet_art`, salvamento assíncrono (`save_async`) e FPS adaptativo (`16ms` ↔ `50ms`).
  - **Android:** `PetView` com aceleração por GPU (sem `LAYER_TYPE_SOFTWARE`), `RectF`/`Path` pré-alocados, decodificação assíncrona de arte HD com cache de máscara, registro single-writer `_LIVE_BRAINS` e parada de sensores/timers com tela apagada.
- **Segurança & Privacidade Endurecidas:**
  - Chaves de API protegidas com **Windows DPAPI** no PC e **AndroidKeyStore AES-256-GCM** no Android.
  - Visão da tela bloqueia captura se **qualquer janela visível** no monitor for sensível (bancos, gerenciadores de senha, abas privadas, `.env`, 2FA); `enviar_memorias_nuvem=False` por padrão; `allowBackup="false"` + `data_extraction_rules.xml` no Android.
- **Arquitetura Modular & Build Reprodutível:**
  - Serviços PC extraídos em `pc/pestinha/services/` (incluindo `FocusTimerService` que preserva o Pomodoro ao fechar a Central) e `PlusHubDialog` modularizado em `pc/pestinha/ui/plus_hub/`.
  - Fonte única de versão `VERSION` + `shared-core.txt` + `pc/requirements.lock` + Gradle 9 com APKs menores por ABI (`arm64-v8a`, `armeabi-v7a`, `x86_64`) além do APK `universal`.

## Desenvolvimento Rápido

```powershell
# Verificar sincronização do núcleo compartilhado PC <-> Android
.\pc\.venv\Scripts\python.exe .\tools\sync_shared_core.py --check

# Testes PC (lint + suíte completa headless)
cd pc
.\.venv\Scripts\python.exe -m pyflakes pestinha tests main.py
$env:QT_QPA_PLATFORM='offscreen'; .\.venv\Scripts\python.exe -m pytest -q

# Gerar executável portátil Windows (lê VERSION automaticamente)
.\tools\build_exe.ps1

# Testes & APKs Android (JDK 21 + Gradle 9 Wrapper)
cd android
.\gradlew.bat testUniversalDebugUnitTest verifyReleasePayload
```

## Licença

[GNU General Public License v3.0 or later (GPL-3.0-or-later)](LICENSE).
