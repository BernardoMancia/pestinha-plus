# Pestinha+ (`v3.3.2`) — PC & Android

Edição evoluída e independente baseada em [duOCELOT/pestinha-duOCELOT](https://github.com/duOCELOT/pestinha-duOCELOT) e [mille-okws/pestinha](https://github.com/mille-okws/pestinha), sob licença **[GNU GPL-3.0-or-later](LICENSE)**.

- **Versão única:** [`VERSION`](VERSION) (`3.3.2`)
- **Privacidade & Segurança:** [`PRIVACIDADE.md`](PRIVACIDADE.md)
- **Histórico completo:** [`CHANGELOG.md`](CHANGELOG.md)

## Estrutura do Repositório

- **[`pc/`](pc/)** — Aplicativo Desktop (`PestinhaPlus_v3.3.2.exe` único sem subpastas, spec em `pc/PestinhaPlus.spec`) em Python 3.11+ / PySide6 com Mochila Autônoma, brinquedos físicos (Laser, Caixa de Música, Petisco), Radar de Notícias 100% PT-BR, Notebook **PetOS** com 6 funções reais + Mini-Terminal `/comandos`, Loja de Pesticoins, Efeitos Climáticos, Central em 11 abas (`pestinha/ui/plus_hub/`), Super Cérebro LIF v4, portal QR criptografado com sync 2 vias e Jetpack Voador.
- **[`android/`](android/)** — Aplicativo Android nativo (`org.pestinha.plus`, `versionCode 303020+`) compilado com **Gradle 9.1.0 + AGP 9.0.1 + Chaquopy 17.2.0** em 4 flavors de ABI (`universal`, `arm64-v8a`, `armeabi-v7a`, `x86_64`), com **PetComputerActivity (PetOS + Terminal)**, **BackpackShopActivity (Mochila & Loja)**, Radar de Notícias 100% PT-BR (16 fontes com `gzip`), `PetView` GPU com temas de notebook e efeitos climáticos, leitor nativo de QR Code (`Camera2` + ZXing `3.5.3`) e registro single-writer em Python.
- **[`tools/`](tools/)** — Ferramentas versionadas de build e integridade (`tools/sync_shared_core.py --check` com 31 módulos em `shared-core.txt` e `tools/build_exe.ps1`).
- **[`docs/ci-templates/`](docs/ci-templates/)** — Templates prontos de GitHub Actions (`shared-core-drift.yml`, `pc-tests.yml`, `android.yml`) para ativação em `.github/workflows/`.

## Destaques da Versão `v3.3.0`

- **Mochila Autônoma & Novos Brinquedos Físicos (PC & Android):** o pet anda/voa até sua bolinha, notebook, novos brinquedos (**Ponteiro Laser**, **Caixa de Música**, **Petisco Arremessável**) e bilhetes soltos para pegar e guardar sozinho, com trava individual por item.
- **Radar de Notícias 100% em Português (PT-BR):** 16 fontes brasileiras verificadas (g1, Agência Brasil, BBC Brasil, InfoMoney, Money Times, Livecoins, Tecnoblog, Canaltech, IGN Brasil e ge) em 9 categorias, balão clicável no PC/Android e suporte a RSS PT-BR personalizado.
- **Computador do Pet (`PetOS`) com 6 Funções + Mini-Terminal `/comandos`:** Jornal PT-BR, Monitor de Saúde do PC/Celular, Clima Open-Meteo PT-BR com **Efeitos Climáticos Visuais** no pet, Cotações BRL (USD/EUR/BTC), Foco/Pomodoro e Estúdio Criativo (melodias chiptune + **Relatório Diário / Cápsula de Memórias**).
- **Economia Pesticoins & Loja do Pet:** ganhe moedas nas interações e desbloqueie brinquedos físicos, Guarda-Chuva, Cachecol, Partículas Estelares e **5 temas de notebook** — tudo sincronizado em 2 vias entre PC e Android via Portal QR criptografado!
- **Base sólida da `v3.2.0` mantida e ampliada:** Portal QR criptografado `v2`, 60+ ícones vetoriais HD no PC e 54 no Android, zero travamentos (WinRT nativo / `PetView` GPU), DPAPI + AndroidKeyStore e 4 APKs por ABI.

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
