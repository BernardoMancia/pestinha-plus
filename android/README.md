<div align="center">

# Pestinha+ Android (`v3.1.1`)

**Um companheiro virtual flutuante com Super Cérebro Neural LIF v4, mobilidade turbinada, Jetpack Voador, arte detalhada em HD, 17 acessórios em camadas, Estilingue Transparente e sincronização local com o PC.**

Pets sobre os aplicativos · Mobilidade Calmo/Ativo/Hiperativo · Jetpack Voador 🚀 · Arte HD otimizada (`< 3 MB` RAM) · 17 Acessórios em Camadas · Estilingue Transparente · Quebra-blocos · Teletransporte Wi-Fi PC ↔ Android

**`v3.1.1` (`versionCode 311`, `org.pestinha.plus`)** · Android 8.0+ (API 26–35) · `arm64-v8a` / `armeabi-v7a` / `x86_64`

</div>

---

## Conheça o Pestinha+ Android

O **Pestinha+** vive em uma janela transparente sobre seus aplicativos, com pacote independente (`org.pestinha.plus`, instalável lado a lado com o Pestinha original `org.pestinha.android`) e núcleo Python nativo via Chaquopy (**não precisa de Termux, Ubuntu ou VNC**).

### Novidades da `v3.1.1`

- **Mobilidade Turbinada (`Calmo / Ativo / Hiperativo`):** caminhada contínua muito mais viva e responsiva de ponta a ponta da tela, com modo **Ativo** como padrão, saltinhos espontâneos e seletor de ritmo na tela principal.
- **Equipamento Jetpack Voador 🚀 (17º acessório, liberado desde o início):** propulsores duplos HD com chamas animadas, partículas de fogo/fumaça e som retrô `"jetpack"`. Quando equipado, o pet decola sozinho em rajadas de `3–9s` pela tela toda com combustível recarregável no chão e pode decolar instantaneamente pelo menu rápido (**Jetpack**) ou pela tela principal.
- **Super Cérebro Neural LIF v4 + Evolução Contínua:**
  - **1.340 neurônios**, **77 pools**, **121.451 sinapses** e **358 vias plásticas** sincronizados com o PC.
  - Evolução automática periódica (a cada 10 minutos + consolidação de sono), **DNA evolutivo de personalidade**, QI progressivo (*Mente Singular*, *Consciência Única*), memórias de vida e gravação atômica com recuperação `.bak`.
- **Arte Detalhada HD Otimizada para Memória e Bateria:**
  - Os 5 personagens nativos (*Bryan, Jorge, Mimir, Luna, Presidente*) usam arte HD transparente com olhos animados alinhados por personagem.
  - Decodificação com `BitmapFactory.Options.inSampleSize` e sprites limitados a `<= 256px`: o cache completo dos 5 personagens ocupa **`< 3 MB` de RAM** (redução de ~90% frente à decodificação bruta) e FPS adaptativo reduz o consumo de bateria quando o pet está calmo ou dormindo.
- **17 Acessórios Separados em Camadas Intercambiáveis:**
  - Trocar ou combinar acessórios mantém o **corpo base HD** recolorido (sem cair para vetor simples) e aplica sombreamento e degradê em todos os 17 acessórios (*óculos, gravata, elmo viking, laço, barba, faixa, coroa, fone gamer, chapéu de mago, óculos escuros, aura neon, capa, asas, bigode, cartola, chapéu pirata e **Jetpack Voador***).
- **Estilingue Transparente HD + Mini-Games:**
  - **Estilingue Transparente** sobre os apps com puxada elástica, previsão de trajetória, inclinação dinâmica em voo, partículas de impacto e fases progressivas.
  - Também inclui **Quebra-blocos Transparente**, **Caça-Bugs**, **Jokenpô Trapaceiro**, **Quiz & Reflexo** e **Roleta da Zueira**.
- **Modelos Locais Leves (100% Opcionais):**
  - Chat offline por padrão; suporte opt-in a **Gemini API** ou servidor **Ollama / LM Studio na rede local** com perfis leves recomendados (`qwen2.5:0.5b`, `qwen2.5:1.5b`, `llama3.2:1b`, `gemma2:2b`, `moondream`) e botão de autodescoberta na rede.
- **Teletransporte & Sync Wi-Fi Local PC ↔ Android:**
  - Transfira ou sincronize seu pet inteiro (cérebro, memórias, XP, visual e pets do Pet Studio) entre PC e celular via QR Code + PIN de 6 dígitos, sem nuvem.

---

## Requisitos e Arquiteturas

| Requisito | Detalhes |
|---|---|
| **Android** | 8.0 (API 26) até Android 15 (API 35) |
| **Pacote** | `org.pestinha.plus` (`versionCode 311`, `versionName 3.1.1`) |
| **Arquiteturas empacotadas** | `arm64-v8a` (principal), `x86_64` (emuladores/tablets x86) e **`armeabi-v7a` (32 bits experimental)** |
| **Assinatura** | APK Release assinado (APK Signature Scheme v2) |

### Nota sobre Android 32 bits (`armeabi-v7a`)

O APK `v3.1.1` compila e empacota integralmente o runtime nativo **32 bits (`armeabi-v7a`)** — incluindo `libpython3.11.so`, `libchaquopy_java.so`, `numpy==1.26.2`, `chaquopy-openblas`, OpenSSL/SQLite e os sprites HD otimizados para `< 3 MB` de RAM. Entretanto, **não há disponibilidade universal prometida para aparelhos 32 bits antigos**, pois dispositivos com pouca RAM livre (ex.: 1–2 GB) ainda dependem de validação em hardware físico compatível.

### Validação de Memória, Bateria e Fluidez em Aparelhos Reais

Para auditar o comportamento no seu aparelho via `adb`:

```bash
adb install -r PestinhaPlus_v3.1.1-release.apk
adb shell dumpsys meminfo org.pestinha.plus
adb shell dumpsys gfxinfo org.pestinha.plus framestats
adb shell dumpsys batterystats org.pestinha.plus
```

---

## Personagens Nativos & Pet Studio

| Personagem | Personalidade e identidade |
|---|---|
| **Bryan** | Curioso e brincalhão; o pequeno caos original |
| **Jorge** | Coach fictício de sátira, com traje dourado e gravata (sem qualquer cobrança ou venda real) |
| **Mimir** | Sábio nórdico resmungão e perspicaz, com elmo viking |
| **Luna** | Curiosa, criativa e afetuosa, com cabelo e laço |
| **Presidente** | Bem-humorado, contador de histórias, com barba e faixa |
| **Pet Studio** | Crie personagens personalizados ilimitados com cores, acessórios, frases e temperamento neural |

---

## Como Interagir

| Gesto | Ação |
|---|---|
| Toque | Cutucar e provocar reação |
| Dois toques | Fazer carinho (partículas + reforço neural) |
| Arrastar | Mover o pet pela tela |
| Segurar | Abrir menu rápido (jogos, bolinha, carinho, dança, modo duo, fixar posição, painel) |
| Notificação / Tela Bloqueada | Botões rápidos de Carinho, Piada, Tela Viva e Recolher |

---

## Privacidade

- Todas as memórias, cérebro neural, fatos do dono, rotina e backup ficam salvos exclusivamente no aparelho.
- RSS de notícias, Gemini API e Ollama local são **100% opcionais** e só fazem conexões quando ativados pelo usuário.
- O aplicativo **não lê conteúdo de outros apps nem mensagens privadas** no Android.

---

## Roadmap & Status (`v3.1.1`)

- [x] Integrar arte detalhada dos cinco personagens, com transparência e olhos animados.
- [x] Refinar a fidelidade das artes às referências aprovadas (alinhamento preciso dos olhos e recolorização HSV da moldura).
- [x] Separar todos os acessórios em camadas intercambiáveis de igual acabamento (16 camadas sombreadas sobre o corpo HD base).
- [x] Criar jogo de **Estilingue Transparente** com o pet (disponível no Android e no PC, com arte HD e partículas).
- [x] Ampliar interações e personalidade dos pets (Super Cérebro LIF v4, CognitiveBrain v4 com DNA único, evolução periódica, truques, shows, modo duo e comédia adaptativa).
- [x] Avaliar modelos locais leves para funções específicas, com ativação opcional (perfis `qwen2.5:0.5b/1.5b`, `llama3.2:1b`, `gemma2:2b`, `moondream` e autodescoberta Ollama/LM Studio).
- [x] Avaliar **Android de 32 bits (`armeabi-v7a`)**: dependências Python 3.11 + NumPy/OpenBLAS compiladas, empacotadas e verificadas no APK Release (`lib/armeabi-v7a/` + `requirements-armeabi-v7a.imy`); validação em hardware físico 32 bits pendente de aparelho compatível (sem disponibilidade prometida).
- [ ] Validar memória, bateria e fluidez das novas artes em aparelhos reais (otimizações `inSampleSize` `< 3 MB` + FPS adaptativo implementadas e verificadas em testes automatizados; validação final em aparelhos físicos em andamento).

---

## Compilar & Testar Localmente

```bash
# Testes Python do núcleo Android
PYTHONPATH="app/src/main/python:pestinha/core:." pytest -q

# Build Debug + Release + verificação de payload + lint + testes JVM
./gradlew assembleDebug verifyDebugPayload assembleRelease verifyReleasePayload testDebugUnitTest lintVitalRelease lintDebug
```

## Créditos e Licença

Baseado em [duOCELOT/pestinha-duOCELOT](https://github.com/duOCELOT/pestinha-duOCELOT) e [mille-okws/pestinha](https://github.com/mille-okws/pestinha). Código distribuído sob **[GNU GPL-3.0-or-later](LICENSE)**.
