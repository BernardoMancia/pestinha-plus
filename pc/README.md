# Pestinha+ Desktop (`v3.3.0`)

Companheiro virtual interativo de área de trabalho com **Mochila Autônoma**, **Radar de Notícias 100% PT-BR**, **Computador PetOS** (6 funções reais + Mini-Terminal `/comandos`), **Loja de Pesticoins**, **Efeitos Climáticos**, **Super Cérebro Neural LIF v4**, **Jetpack Voador** e portal QR criptografado com sincronização 2 vias PC ↔ Android.

---

## Principais Recursos (`v3.3.0`)

| Recurso | Como funciona |
|---|---|
| **Mochila Autônoma & Novos Brinquedos** | O pet anda ou voa até a bolinha, notebook, **Ponteiro Laser**, **Caixa de Música**, **Petisco Arremessável** e bilhetes soltos para pegar e guardar sozinho — com trava individual por item na aba **Mochila & Loja**. |
| **Radar de Notícias 100% PT-BR** | 16 feeds brasileiros oficiais em 9 categorias (g1, Agência Brasil, BBC Brasil, InfoMoney, Money Times, Livecoins, Tecnoblog, Canaltech, IGN Brasil, ge), balão de fala clicável para abrir matérias e suporte a RSS HTTPS personalizado. |
| **Computador PetOS & Mini-Terminal** | Clique no notebook do pet para abrir Jornal PT-BR, Saúde do PC (CPU/RAM/Disco/Bateria), Clima Open-Meteo PT-BR (com efeitos visuais de chuva/guarda-chuva, calor e frio/cachecol), Cotações BRL (USD/EUR/BTC), Foco Pomodoro, Estúdio Criativo + Relatório Diário e comandos `/ajuda`, `/noticias`, `/clima`, `/dolar`, `/saude`, `/pegar`, `/guardar`. |
| **Economia Pesticoins & Loja** | Ganhe moedas em interações, tarefas, foco e mini-games para comprar brinquedos físicos, itens climáticos e 5 temas visuais para o Notebook PetOS. |
| **Portal QR Criptografado & Sync 2 Vias** | Gera QR Code ISO no PC para o app Android escanear com a câmera e **Puxar o pet** ou **Sincronizar em 2 Vias** (`POST /sync`), sincronizando também mochila, loja e cápsulas diárias. |
| **Ícones Vetoriais HD & Anti-Freeze** | 60+ ícones `QPainter` HiDPI nas 11 abas da Central, WinRT GSMTC nativo sem PowerShell, `save_async()` em thread dedicada e FPS adaptativo (`16ms` ↔ `50ms`). |
| **Super Cérebro LIF v4 + Jetpack** | **1.340 neurônios**, **121.451 sinapses**, **28 conquistas**, mobilidade multi-monitor de ponta a ponta e **Jetpack Voador**. |

---

## Requisitos e Execução

- **Windows 10 ou 11** (Python 3.11+).
- Dependências travadas em [`requirements.lock`](requirements.lock) e especificadas em [`requirements.txt`](requirements.txt).

```powershell
pip install -r requirements.txt
python main.py --direto
```

### Executável Único Portátil (`PestinhaPlus_v3.3.0.exe`)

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
