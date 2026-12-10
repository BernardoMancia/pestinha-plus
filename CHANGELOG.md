# Changelog — Pestinha+ (PC & Android)

Histórico unificado das versões do **Pestinha+** (PC Windows e Android `org.pestinha.plus`). Versões históricas anteriores do projeto upstream Android (`0.13`–`0.22`) foram preservadas em [`docs/upstream-archive/android-versions/`](docs/upstream-archive/android-versions/).

## `v5.1.3` (2026-12-09)

### Jetpack Visível em Arte HD & com Fone Gamer, Decolagem Imediata ao Equipar, Autonomia & Proteção da Arte dos Personagens (PC & Android)
- **Visual do Jetpack Redesenhado (`pc/pestinha/body/desenho_rosto.py`, `pc/pestinha/body/pet.py`, `pc/pestinha/ui/plus_hub/widgets.py`, `android/app/src/main/java/org/pestinha/android/PetView.java`):** reposicionadas as turbinas laterais de `±62 px` para `±70 px` (fora das conchas do `fone_gamer` e da arte HD `132×132`), com aletas estabilizadoras laranja, topo metálico, núcleo reator ciano, bocais reforçados, chamas duplas mais visíveis, partículas de exaustão alinhadas e pré-visualização com chama piloto na aba Visual & Som.
- **Decolagem Imediata & Proteção do Voo Manual (`pc/pestinha/app.py`, `pc/pestinha/mind/inventory_ctl.py`, `pc/pestinha/controle/interacao.py`, `pc/pestinha/ui/plus_hub/tab_visual.py`, `pc/pestinha/core/jetpack.py`, `android/.../PetService.java`):** equipar o Jetpack pelo menu, pela aba Visual & Som (botão ou checkbox + Salvar) ou clicar em **Pegar** na Mochila agora sincroniza o inventário e aciona a decolagem imediatamente; voos manuais no PC não são mais cancelados por `fullscreen` em outro monitor e voos no Android não são mais cancelados quando o modo inclinação (`useTilt`) está ligado.
- **Autonomia do Jetpack & Emoções v5 (`core/inventory.py`, `core/jetpack.py`, `android/.../RoamController.java`):** o Jetpack passou a ser tratado como equipamento vestível independente do limite de 3 brinquedos no chão (permitindo que pets como o Bryan peguem e voem sozinhos), com todas as `8` emoções alegres/ativas da v5 recebendo bônus de voo, recarga mais ágil (`0,30/s`) e decolagem a partir de `40%` de combustível.
- **Proteção da Arte HD e Acessórios Assinatura (`pc/pestinha/body/pet_art.py`, `pc/pestinha/core/autonomy.py`, `android/.../PetView.java`):** personagens com arte própria (`palacio`, `lupy`, `dokkie`, `delphy`, `luke`) mantêm sempre sua arte HD de espécie sem reverter para o visor padrão caso um acessório seja alterado, e o guarda-roupa autônomo passou a proteger todos os acessórios assinatura contra remoção automática.

## `v5.1.2` (2026-12-09)

### Correção Definitiva de Áudio/Voz (Win32 `waveOut`), Reparo Piper/ONNX & Correções de Microfone/Volume (PC & Android)
- **Reprodução Nativa Win32 `waveOut` sem Ruído nem Travamentos (`pc/pestinha/plataforma/audio_router.py`, `pc/pestinha/services/voice_engine.py`, `pc/pestinha/services/music_player.py`):** substituído o `QAudioSink` em thread Python sem event loop Qt (que causava estalo/barulho e travamento sob WASAPI no Windows) pelo motor nativo `winmm.dll` (`waveOutOpen` com `CALLBACK_EVENT`, `WaitForSingleObject`, structs x64 exatos de `18`/`48`/`84` bytes, conversão estéreo `16-bit`, rampa suave anti-estalo de `6 ms` + `45 ms` de cauda de drenagem e `waveOutReset` imediato para interrupção instantânea por prioridade).
- **Roteamento Thread-Safe e Proteção Anti-Auto-Susto (`audio_router.py`, `app.py`):** `resolve_active_audio_output()` agora opera sem criar `QMediaDevices` em threads secundárias no Windows (`list_winmm_audio_outputs()` + mapeamento de `szPname`), `VolumeGuard.set_max_shout_cap()` foi adicionado (corrigindo o slider de teto de grito na aba Visual & Som), `edge-tts` ganhou decodificação MP3 real via PyAV (`av`), e `audio_analyzer.update()` suprime a própria voz do pet (`suppress_self`) para evitar falsos sustos.
- **Microfone Float32/Estéreo & Instalador CUDA/Voz Idempotente (`pc/pestinha/plataforma/mic_listener.py`, `tools/install_cuda_accelerator.ps1`):** `_poll_qt_io()` agora respeita `QAudioFormat.Float`, `Int32`, `UInt8`, `Int16` e mixagem multicanal em vez de interpretar bytes float32 como `int16`; o instalador verifica importação Python real (`onnxruntime`, `piper_tts`, `edge_tts`, `faster_whisper`) em vez de checar apenas existência de pasta.

## `v5.1.1` (2026-12-09)

### Coleira Rosa Oficial do Luke (PC & Android)
- **Arte HD e Visual Vetorial do Luke (`assets/art/luke-hd.png`, `pets/luke.json`, `body/pet_art.py`, `PetView.java`):** adicionada coleira rosa brilhante (`#ff69b4`) com fivela prateada e pingente de patinha verde-esmeralda na arte HD `1024×1024` transparente do Luke (PC e Android), além do acessório `coleira_goodboy: "#ff69b4"` pré-equipado no modo vetorial sem sobreposição dupla no modo HD (`BAKED_ACCESSORIES["luke"]`), recalibração fina dos olhos (`-3,5 px`), atualização da descrição/recadinhos e prompt de persona.

## `v5.1.0` (2026-12-09)

### 5 Novos Personagens Oficiais (Elenco 5 → 10), 5 Novos Acessórios Livres (25 → 30), Identidade Canônica & Timbre Vocal Individual (PC & Android)
- **5 Novos Personagens Jogáveis em PC & Android (`pets/{palacio,lupy,dokkie,delphy,luke}.json`, `assets/art/{palacio,lupy,dokkie,delphy,luke}-hd.png`):**
  - **Palacio Corleone (`palacio`, seed `49979687`):** Guaxinim (*Xinos Bobus Preguiçosus*) amigável, teimoso, preguiçoso, gaymer e ouvinte — camisa florida, tatuagem tribal, colar de pizza 🍕, olhos rubi `#d63232`; ama pizza, D&D, viajar, músicas, amigos e esportes; detesta pudim, remédio, falsidade e solidão.
  - **Lupy (`lupy`, seed `67867967`):** Lobo-leãozinho cinza com manchas e juba ciano neon `#00f0ff`, fones de estúdio DJ e duas patinhas ciano no peito — apaixonado por música, sintetizadores, beats e produção criativa.
  - **Dokkie (`dokkie`, seed `73856093`):** Husky azul-celeste `#5bb0e8` super *Good Boy* com coleira azul e medalha dourada de patinha — leal, empolgado, brincalhão e apaixonado por bolinhas, petiscos e cafuné.
  - **Delphy (`delphy`, seed `86028121`):** Raposa grafite e creme com olhos turquesa `#18c8d8`, franja, chapéu de chef e pin maker — chef criativa e maker prática de impressão 3D.
  - **Luke (`luke`, seed `98245153`):** Dutch Angel Dragon azul-celeste `#1cb0f6` com chifres claros, chevron azul-gelo, asas plumadas e olhos verde-esmeralda `#38c958` — fofo, brincalhão, atrapalhadinho e apaixonado por abraços e sair com os amigos.
- **Pipeline de Arte HD Extensível (`body/pet_art.py`, `PetArt.java`, `PetView.java`):** suporte declarativo `STANDALONE_ART_FILES` (`1024×1024` RGBA transparente com tela preta central calibrada para todas as `18` emoções animadas ao vivo) + preservação automática da paleta canônica (`PRESERVE_ART_PALETTE`), deixando a arquitetura pronta para inclusão futura de novos personagens.
- **30 Acessórios 100% Liberados em PC & Android (`body/desenho_rosto.py`, `core/pet_studio.py`, `core/progression.py`, `Characters.java`, `PetView.java`):** adicionados **`5` novos acessórios vestíveis** para todos os pets (`colar_pizza`, `juba_neon`, `coleira_goodboy`, `chapeu_chef`, `chifres_dragao`) com desenho vetorial próprio em Qt e Android Canvas + sincronização integral dos 6 acessórios cósmicos da v4 no Android (`30/30` paridade).
- **Personalidade Profunda, Gostos Canônicos, Humor, Quiz & Timbre Vocal (`core/self_identity.py`, `core/ai_chat.py`, `core/cognitive_brain.py`, `core/comedy_engine.py`, `core/news_radar.py`, `core/media_classifier.py`, `core/vision_context.py`, `core/minigames.py`, `services/voice_engine.py`, `PetVoiceEngine.java`, `android_brain.py`):** identidades canônicas pré-semeadas no `self_identity.py` (livres para evoluir autonomamente), `PERSONA_PROMPTS` dedicados, `10` traços cognitivos iniciais, piadas nas `6` categorias, recadinhos/cartazes/bilhetes tristes exclusivos, `5` novas perguntas no Quiz e assinatura leve de `pitch`/`rate` por personagem na voz.
- **Correções de Estabilidade (`app.py`):** corrigida chamada `show_interactive_card(custom_card=card)` em `execute_free_intent` e proteção de pulsos positivos (`CONQUISTA`/`HUMOR`/`CREATIVE`/`PLAY_RUSH`) enquanto o pet está no castigo.

## `v5.0.0` (2026-12-09)

### Evolução Extrema: CUDA 280M Sinapses na RTX 5070, Voz Emocional PT-BR, Escuta, Música, Memes, 18 Emoções, 14 Brinquedos Livres, Expressão 100% Livre & `SelfModuleForge` (PC & Android ≤ 8 GB RAM)
- **Zero Loja & Tudo Liberado (`core/shop.py`, `core/inventory.py`, `core/progression.py`, `world/toys_extra.py`, `ui/plus_hub/tab_backpack_shop.py`, `BackpackShopActivity.java`):** removida integralmente a loja e qualquer bloqueio por Pesticoins; **`14` brinquedos interativos livres** (+8 novos: Novelo de Lã, Varinha de Bolhas, Aviãozinho de Papel, Patinho Dev, Globo de Festa, Mini Lousa, Cama Elástica, Dado Mágico), **`25` acessórios combináveis livres** (+6 novos), **`7` temas de notebook livres** (+Aurora, +Vaporwave) e **`48` conquistas**.
- **18 Emoções Vivas & Super Cérebro LIF v7 (`core/emotion.py`, `core/nervous_system.py`, `body/desenho_rosto.py`, `PetView.java`):** expansão de `9 → 18` emoções com renderização facial e prosódia vocal dedicadas; **`14` neuromoduladores** (+Anandamida, Adenosina, Histamina, Vasopressina), **`152` núcleos** (`68` sensoriais + `48` inter + `36` motores) e **`1.848` vias plásticas** (`LEARNED_VERSION = 7`).
- **Motor CUDA Nativo NVRTC 12.9 + Game Mode Guard (`plataforma/cuda_driver.py`, `plataforma/cuda_loader.py`, `core/cuda_brain_backend.py`, `services/vram_orchestrator.py`, `tools/install_cuda_accelerator.ps1`):** execução real de **`279.969.792` sinapses `int8` CSR** (`65.536` neurônios) diretamente na RTX 5070 (SM 12.0 Blackwell) via `nvcuda.dll` + `nvrtc64_120_0.dll` em **`3,48 ms`/passo** (`+947 MB` VRAM), com liberação instantânea de 100% da VRAM em **`22,2 ms`** (`+0,0 MB` drift) em jogos/tela cheia.
- **Voz Emocional PT-BR + Saída Ativa + `VolumeGuard` (`plataforma/audio_router.py`, `services/voice_engine.py`, `PetVoiceEngine.java`):** detecção automática da saída de áudio ativa, síntese offline neural via Piper PT-BR (`pt_BR-faber-medium.onnx`, `63 ms` warm) + `edge-tts` + SAPI5 Maria + DSP emocional para todas as `18` emoções, com sussurro e grito seguros restaurando exatamente o volume original após cada fala.
- **Microfone (VAD + Whisper Local) & Músico Polifônico (`plataforma/mic_listener.py`, `services/speech_recognition_svc.py`, `core/music_composer.py`, `services/music_player.py`, `PetMicListener.java`):** escuta opt-in com anti-eco e `faster-whisper`; composição musical polifônica em 6 estilos e reprodutor de pasta local de músicas.
- **Memes, Imagens, GIFs, Desenhos ao Vivo & Cartazes (`core/meme_engine.py`, `world/meme_card.py`, `world/cartazes.py`, `world/mischief.py`, `PetMemeOverlay.java`):** `10` templates visuais nativos, `32` stickers, galeria local de memes/GIFs, pixel-art e rabiscos vetoriais com aprendizado por 👍/👎 e exportação PNG.
- **Identidade Própria, RAG Vetorial 768d, Cognição v7, Expressão 100% Livre & `SelfModuleForge` (`core/self_identity.py`, `core/vector_memory.py`, `core/cognitive_v7_layers.py`, `core/cognitive_brain.py`, `core/expression_planner.py`, `core/self_module_forge.py`, `services/hybrid_cortex.py`):** preferências e aversões autênticas, busca semântica vetorial `768d` (`nomic-embed-text:latest` + fallback `128d`), `10` traços, `QI até 600` (`16` estágios), `6` trilhas de especialização, autobiografia, ações 100% livres não-roteirizadas (`qwen3:latest` JSON + compositor offline) e forja autônoma de módulos Python sob Sandbox AST estrita (`SafeModuleValidator`).
- **Android estritamente limitado até 8 GB de RAM (`DeviceRamGuard.java`, `AndroidManifest.xml`, `PetService.java`, `android_brain.py`):** teto rígido `effectiveRamMb = Math.min(totalRamMb, 8192L)` (`android_8gb` `3,31M` sinapses em `43 MB` CSR / `android_low` `1,15M` sinapses em `15,6 MB` CSR), downgrade automático em `onTrimMemory`, voz emocional Android + microfone opt-in + overlay de memes.

## `v4.0.2` (2026-12-08)

### Correção Definitiva de Travamentos, Fluidez 60 FPS & Otimização Geral (PC & Android)
- **Execução neural 100% fora da thread de interface no PC (`services/neural_worker.py`, `app.py`, `mind/duo_ctl.py`, `controle/sessao.py`):** criado o `NeuralWorker` dedicado (`pestinha-brain`, fila coalescente de slot único sem acúmulo/spiral-of-death) executando `LIFBrain.stimulate/step/learn` em background no modo GUI ao vivo (mantendo execução síncrona determinística em `offscreen`), derrubando o custo de `think()` na thread principal Qt de **`72–1.500 ms`** para **`< 0,2 ms`**, com cadência adaptativa (`125 ms` ativo / `220 ms` ocioso / `350 ms` dormindo/oculto/tela cheia) e isolamento equivalente no Modo Dupla (`scale_profile="android"` + worker dedicado injetado).
- **Otimização do motor esparso LIF v6 CSR (`core/nervous_system.py`):** removida a multiplicação redundante via `np.repeat` em dezenas de milhares de sinapses interneurais por milissegundo (aplicando ganho de habituação apenas nos neurônios sensoriais ativos via `np.searchsorted`), adicionados fatiamento por blocos contíguos no CSR, buffer pré-alocado de limiar, filtro de micro-deltas (`2e-6`) em `_apply_learning()`, swap atômico de `pool_rate`, trava `RLock` e `raster_snapshot()` thread-safe para o Monitor Neural (PC e Android).
- **Persistência 100% assíncrona sem `os.fsync()` na thread da UI (`services/persistence.py`, `services/pet_computer_service.py`):** eliminados todos os travamentos de gravação síncrona em disco (`memory`, `castigo`, `protest`, `sad`, `duo`, `save_plus_state` e `periodic_evolve`), migrados para o executor de I/O em background com coalescência automática de cliques rápidos (mantendo flush síncrono no encerramento e em backups).
- **Polimento de desempenho (PC & Android):** vetorização NumPy do cálculo de luminância/saturação em `screen_vision.py` + redução da cadência local (`45 s → 90 s`), `_audio_timer` da Central ativo apenas na aba **Visual & Som** (`300 ms`), Monitor Neural a `150 ms` com snapshot thread-safe, ajuste do tônico basal de `CARE_WELLNESS` (evitando rajada cortical permanente em repouso) e teto de passo de `200 ms` no `android_brain.py`.

## `v4.0.1` (2026-12-08)

### Auto-Descoberta, Subida Automática e Benchmark de IA Local (Ollama / LM Studio — PC & Android)
- **Subida silenciosa automática do Ollama local (`core/ai_chat.py`):** ao detectar modelos, testar latência ou conversar em modo Ollama (`127.0.0.1:11434`), o Pestinha+ agora localiza automaticamente o binário `ollama.exe` instalado no Windows/desktop, inicia `ollama serve` em segundo plano sem janela (`CREATE_NO_WINDOW | DETACHED_PROCESS`) aguardando a descoberta de GPU (`wait_s=30s`) e tenta fallback automático para LM Studio (`http://127.0.0.1:1234/v1`) quando aplicável — eliminando o erro bruto `WinError 10061`.
- **Filtro inteligente de modelos de chat vs. embedding & suporte Qwen3/thinking (`core/ai_chat.py`):** modelos somente de embedding (como `nomic-embed-text:latest`, via `capabilities` do Ollama ou heurística de nome) são separados e jamais selecionados para chat; modelos padrão de chat (ex.: `qwen3:latest`) são priorizados, usam `"think": false` (com fallback automático para versões antigas do Ollama), `keep_alive: "10m"`, limpeza de tags `<think>` e timeout adequado (`60s` chat / `90s` benchmark de carga fria em GPU).
- **Benchmark de latência resiliente & mensagens PT-BR claras (`core/ai_chat.py`, `ui/plus_hub/tab_chat.py`, `ChatActivity.java`, `android_brain.py`):** o botão **"Testar latência (ms)"** agora resolve automaticamente o modelo de chat instalado caso o padrão (`qwen2.5:1.5b`) não esteja baixado, suporta benchmark do modo Offline (`Super Cérebro LIF v6`), popula os modelos instalados no seletor da aba **Chat IA**, sincroniza a sessão ativa automaticamente e traduz erros de rede/HTTP para diagnósticos amigáveis em PT-BR (no Android, `discover_local_models_api` usa `auto_start=False` com filtragem de embeddings).

## `v4.0.0` (2026-12-08)

### Super Cérebro LIF v6 CSR (>2 Milhões de Sinapses no PC & >1,07 Milhão no Android)
- **Motor Neural Esparso CSR em NumPy puro (`core/nervous_system.py`):** arquitetura assimétrica por perfil (`scale_profile="pc"` com **`6.044` neurônios** e **`2.054.042` sinapses ativas não-nulas** em `23,99 MB` CSR; `scale_profile="android"` com **`4.266` neurônios** e **`1.075.663` sinapses ativas não-nulas** em `12,25 MB` CSR), mantendo **`130` núcleos** idênticos (`60` sensoriais + `38` inter/corticais/moduladores + `32` motores) e **`1.200` vias plásticas** 100% compatíveis na sincronização PC ↔ Android (`LEARNED_VERSION = 6`, migração automática v4/v5 → v6).
- **10 Neuromoduladores Bio-Completos & STDP de 10 Fatores:** Dopamina, Serotonina, Noradrenalina, Acetilcolina + **Oxitocina (`OXYTOCIN`)**, **Endorfina (`ENDORPHIN`)**, **Cortisol (`CORTISOL`)**, **Melatonina (`MELATONIN`)**, **GABA Tônico (`GABA_TONIC`)** e **Glutamato (`GLUTAMATE`)**, modulando plasticidade sináptica, consolidação noturna, humor, autonomia e telemetria ao vivo.

### 6 Novas Camadas Cognitivas (`Cognição v6` — `core/cognitive_v6_layers.py`, `core/cognitive_brain.py`)
- **Memória de Trabalho (`WorkingMemoryBuffer`):** buffer ativo de curto prazo (até 8 slots de saliência modulados por Acetilcolina, Glutamato e poda GABA).
- **Pilha de Metas Próprias (`GoalStackEngine`):** o pet escolhe, acompanha e conclui metas autônomas de acordo com seus traços, hora e estado do humano, rendendo XP e dopamina.
- **Teoria da Mente (`OwnerMentalModel`):** estima o estado atual do humano (`focado`, `relaxado`, `cansado`, `estressado`, `interativo`, `ausente`) e ajusta automaticamente o nível de intrusão e tom de conversa.
- **Metacognição & Autoconsciência (`MetacognitionLayer`):** calcula clareza mental, confiança, carga cognitiva, saturação e gera pensamento interno ao vivo em PT-BR (`inner_thought`).
- **Motor de Sonhos & Replay Noturno (`DreamReplayEngine`):** durante o sono ou consolidação manual, reprocessa memórias, conceitos e músicas favoritas em sonhos narrativos em PT-BR (`dream_journal`), contados espontaneamente ao acordar.
- **Hierarquia Semântica (`SemanticHierarchy`):** organiza automaticamente o grafo de conceitos em 8 macro-domínios de interesse, personalizando notícias PT-BR, enquetes e conversas.

### Escala Completa do Ecossistema, Progressão & Interfaces (PC & Android)
- **Personalidade, QI & Conquistas:** **`8` traços evolutivos** (+`empatico`, +`criativo`), **QI até `360`** (`12` estágios até *Supermente Quântica*), **`34` conquistas** (+6 marcos neurais/cognitivos) e **`19` acessórios combináveis** (+**Halo Sináptico** e **Óculos Neural** desenhados no PC e no Android).
- **Observabilidade total v6:** PC (`NeuralMonitor` com raster otimizado para `6.044` neurônios + 10 neuromoduladores, `EmotionDebugDialog` com 10 neuromoduladores e bloco `Cognição v6`, `PlusHubDialog` **Super Cérebro v6** com botão **"Sonhar & Consolidar Agora"**, `StandbyScreenWindow`) e Android (`BrainTricksActivity`, `EmotionDebugActivity`, `MainActivity`, `QuickMenu`, `LockScreenActivity`, `PetView`, `PetService` com balão de sonho ao acordar), todos com **`35/35` módulos compartilhados** idênticos.

## `v3.4.2` (2026-12-08)

### Correção Definitiva do Loop Infinito do Ponteiro Laser (PC & Android)
- **Sessão automática e cooldown do Ponteiro Laser (`core/inventory.py`, `world/toys_extra.py`, `mind/inventory_ctl.py`, `PetWorld.java`, `android_brain.py`):** corrigido o bug em que o próprio pet resetava `last_interaction` ao se aproximar do ponto vermelho (`< 65 px`), impedindo o brinquedo de ser guardado. Agora o Ponteiro Laser encerra a sessão automaticamente após **`26 s`** sem arraste humano ou **`5` capturas**, aplica **`4 min`** de descanso (`LASER_COOLDOWN_S = 240 s`) antes de poder ligar de novo sozinho, recolhe automaticamente lasers antigos ao iniciar o app (sem crash no boot) e conta pausas naturais caso esteja travado pelo usuário.
- **Atalho direto no PC (`controle/interacao.py`):** novo item **"Desligar / Guardar Ponteiro Laser"** no topo do menu de clique direito sempre que o ponto vermelho estiver ativo na tela.

## `v3.4.1` (2026-12-07)

### Modo Debug de Sentimentos — Causas & Motivos em Tempo Real (PC & Android)
- **Rastreamento causal no núcleo emocional (`core/emotion.py`, `core/emotion_debug.py`):** `EmotionState` agora registra o motivo exato de cada evento forçado (`override_reason`), as contribuições motoras da rede neural LIF v5 que puxam valência/agitação (`last_contributions`) e o histórico das últimas 40 mudanças de humor (`history`). Novo motor compartilhado `build_emotion_debug_report()` explica em PT-BR claro **como o pet está se sentindo**, **por que** e **todos os motivos ranqueados por peso** (overrides ativos, necessidades fisiológicas, cuidados, protestos de raiva/saudade, sensores ativos, motores LIF v5, neuromoduladores e contexto), além de dica prática e exportação de diagnóstico.
- **Janela Modo Debug no PC (`ui/emotion_debug_dialog.py`):** janela dedicada ao vivo (`400 ms`) com sentimento atual colorido, explicação direta, barras de Valência × Agitação, lista ranqueada de motivos, necessidades/neuroquímica LIF v5, sensores/motores ativos, linha do tempo de humor, opção **Fixar no topo**, **Copiar Diagnóstico** e atalhos rápidos — acessível direto pelo clique direito no pet, Hero Card da Central, aba Super Cérebro v5 e bandeja do sistema.
- **Tela Modo Debug no Android (`EmotionDebugActivity.java`, `QuickMenu.java`, `MainActivity.java`, `BrainTricksActivity.java`):** diagnóstico ao vivo completo em PT-BR (`emotion_debug_api`) acessível pelo menu rápido do pet (`Debug`), tela inicial (`Recursos Pestinha+`) e `Super Cérebro v5` (também atualizado para exibir métricas LIF v5 com 4 neuromoduladores).

## `v3.4.0` (2026-12-07)

### Física 100% em Pé, Recuperação Emocional Orgânica & 12 Animações Vivas (PC & Android)
- **Postura ereta garantida (`core/physics.py`, `world/pet.py`, `body/behavior.py`, `PetWorld.java`, `PetView.java`):** eliminado o travamento angular em `±90°`/`180°` e a caminhada pulando de lado (`resting_angle() -> 0.0`, mola upright criticamente amortecida, impulso vertical corrigido e recuperação natural ao pousar/arrastar).
- **Recuperação emocional orgânica (`core/protesto.py`, `core/homeostasis.py`, `core/emotion.py`, `core/care_state.py`):** rompido o bloqueio permanente na expressão triste — `sad_protest` agora decai organicamente com interações positivas (`relieve()`), carência offline possui teto justo e interações positivas superam tristeza sem apagar nenhum histórico salvo.
- **12 animações vivas (PC & Android):** respiração orgânica, piscar natural, olhar direcional para o cursor/alvo, pulinho alegre (`bounce_joy`), espreguiçar/bocejar (`stretch_yawn`), chacoalhada animada (`wiggle_excite`), espiadinha curiosa (`explore_peek`), comemoração (`celebrate`), balanço musical, squash-and-stretch físico, transições suaves e micro-expressões.

### Super Cérebro LIF v5 & Cognição v5 (`core/nervous_system.py`, `core/cognitive_brain.py`)
- **Rede Neural LIF v5:** expandida para **`2.330` neurônios**, **`95` núcleos**, **`385.881` sinapses** em `float32` (`14,17 MB`, média de `7,02 ms` por passo de `100 ms`), **`642` vias plásticas**, 4 neuromoduladores (Dopamina, Serotonina, Noradrenalina, Acetilcolina), STDP assimétrico de 4 fatores e migração automática v4→v5 (`12 → 16` neurônios por canal sensorial).
- **Cognição v5:** cadeia de Markov de atividades com detecção de surpresa, Contextual UCB1 Bandit, grafo associativo de conceitos, perfil de atenção por hora do dia (24h), afinidade de animações e histórico de enquetes respondidas.

### Autonomia Quase Completa, Leitura Própria de Notícias & Cartões Interativos (PC & Android)
- **Motor de Autonomia (`core/autonomy.py`):** 3 níveis (`full` / `balanced` / `manual`) com guardrails respeitando travas manuais do usuário, permitindo ao pet decidir sozinho quando trocar acessórios/temas do notebook, abrir brinquedos, comer petiscos, dançar, comentar ou puxar interações.
- **Leitura autônoma de notícias PT-BR (`core/news_radar.py`, `NewsRepository.java`):** `read_mode="autonomous"` decide espontaneamente quando ler manchetes relevantes para os interesses do dono, com proteção SSRF e limite anti-gzip-bomb.
- **Cartões Interativos na tela (`core/interactive_cards.py`, `world/interactive_card.py`, `InteractiveCardOverlay.java`):** o pet cria e exibe cartões clicáveis para **enquetes**, **quizzes**, **pedra-papel-tesoura**, **caixa misteriosa**, **check-in de humor**, **respostas rápidas** e **enquete personalizada**, alimentando o aprendizado cognitivo e o LIF v5.

### Interface Simplificada, Renomeação do Pet & Identidade do Usuário (PC & Android)
- **Interface enxuta:** PC `PlusHubDialog` com Hero Card + navegação lateral simplificada e menus de clique direito/bandeja mais limpos; Android `MainActivity` com Hero Card, 4 atalhos rápidos e 4 grupos recolhíveis + `QuickMenu` atualizado (`Enquete`, `Cérebro v5`).
- **Renomeação por pet & detecção do dono:** renomeie qualquer pet (`custom_name` persistido e sincronizado PC↔Android) e detecção automática do nome do usuário do PC (`user_identity.py`) e Android (`Characters.detectDeviceOwnerName`), sempre editável pelo usuário.

### Estabilidade, Segurança, LAN Sync & Otimizações
- **Correções e segurança:** `save_async` e retry WinError 5/32 (`store.py`), validação estrita `http/https` + loopback em `ai_chat.py`, `qr_token` de 128 bits + PBKDF2 `request_token` + guarda atômica no `lan_sync.py`, áudio vetorizado em memória sem arquivos temporários (`sound_engine.py`), otimizações de Z-Order/canvas/timers, suporte completo a Android 15 `WindowInsets` e tema claro.

## `v3.3.2` (2026-12-06)

- **Watchdog real de Z-Order Win32 (PC):** `ensure_always_on_top()` agora inspeciona a pilha real de janelas via `GetWindow(..., GW_HWNDPREV)` (ignorando janelas DWM cloaked e overlays próprios) e re-promove o pet mesmo quando o bit `WS_EX_TOPMOST` permanecia ligado atrás de janelas fullscreen/borderless, barra de tarefas ou popups no Windows 11; corrigido `sem_foco_nativo` para aplicar `WS_EX_TOPMOST` exclusivamente via `SetWindowPos`.
- **Proteção de overlays e Espiadinha segura (PC):** `ensure_front()` permanece ativo mesmo durante `fullscreen`, `mesa.sentado` e `castigo`; reafirmação automática de toda a pilha de overlays (`pet`, `caderno`, `speech_bubble`, `bolinha`, brinquedos e placas) em cada mudança de janela em foco (`GetForegroundWindow`) e fechamento de menus; Espiadinha (`esconder_janelas`) agora sai imediatamente ao trocar de janela, recusa janelas sem margem real de espiada, não dispara em ociosidade/tristeza e vem desligada por padrão (`False`, opt-in); novo atalho **"Trazer para frente das telas"** na bandeja do sistema.
- **Pôsteres, bilhetes e cartazes inteiros dentro de um único monitor (PC multi-monitor):** entregas (`deliver`), solturas (`release`), `tick()`, `rescue_entities()` e `protest_ctl.carry()` agora mantêm todos os 4 lados de memes, fotos, post-its e placas/bandeiras 100% dentro de um único monitor, evitando cortes na costura entre telas de resoluções/alturas diferentes; folga interna ampliada para cantos inclinados (`tilt`).

## `v3.3.1` (2026-12-06)

- **Ciclo de pausa natural no notebook (PC & Android):** o pet agora fica no notebook por até `35s` (ou `16s` em consultas rápidas do PetOS) e levanta automaticamente com um pulinho para explorar/brincar por pelo menos `50s` — mesmo enquanto IDEs (`PROGRAMMING`) mantêm o canal `WORK` ativo (permanecendo contínuo apenas durante sessões de Pomodoro ativas).
- **Saída livre por arraste, brincadeira e menu:** arrastar o pet, jogar bolinha/laser/petisco ou iniciar dança/perseguição libera o pet do notebook imediatamente sem puxá-lo de volta; novo item **"Sair do notebook (Levantar)"** no menu de clique direito.
- **Esquema de `versionCode` por ABI sem colisão entre patches (`303010..303013`)** no `android/app/build.gradle`.

## `v3.3.0` (2026-12-05)

### Mochila Autônoma & Novos Brinquedos Físicos (PC & Android)
- **Mochila Autônoma (`core/inventory.py` + `mind/inventory_ctl.py` + `BackpackShopActivity`):** o pet anda ou voa fisicamente até sua bolinha, notebook, brinquedos extras e bilhetes/memes soltos para **pegar e guardar sozinho na mochila** conforme humor, energia, sono e ociosidade — com trava individual por item (`Travar`/`Destravar`) para o usuário manter controle absoluto.
- **3 novos brinquedos físicos interativos (`world/toys_extra.py` & `PetWorld.java`):** **Ponteiro Laser** perseguível pela tela, **Caixa de Música Portátil** com composições chiptune e **Petisco Arremessável** com física para o pet correr, pegar e comer.

### Radar de Notícias 100% em Português (PC & Android)
- **16 fontes PT-BR oficiais verificadas (`core/news_radar.py` & `feed-catalog.json`):** g1 (últimas, mundo, economia, tecnologia, games, ciência e saúde), Agência Brasil (últimas e economia), BBC News Brasil, InfoMoney, Money Times, Livecoins, Tecnoblog, Canaltech, IGN Brasil e ge (esportes) em 9 categorias — removendo todos os feeds em inglês e adicionando suporte a descompressão `gzip` + validação HTTPS/anti-XXE.
- **Leitura viva no PC e no Android:** balão de fala clicável para abrir a matéria direto no navegador, aba dedicada **Notícias PT-BR** na Central do PC, suporte a feeds RSS HTTPS personalizados em português e atalho de ativação rápida no Android.

### Computador do Pet (`PetOS`) & Mini-Terminal `/comandos` (PC & Android)
- **6 funções reais no notebook do pet (`core/pet_computer.py`, `PetOSDialog`, `PetComputerActivity`):**
  1. **Jornal PT-BR:** busca e comenta manchetes brasileiras direto no notebook.
  2. **Monitor de Saúde do Sistema:** CPU, RAM, disco e bateria no PC (`psutil`); bateria, temperatura, RAM e armazenamento no Android (`BatteryManager`/`ActivityManager`/`StatFs`) com alertas inteligentes.
  3. **Clima & Tempo Real:** consulta Open-Meteo em português (sem API key, busca por cidade) e ativa **Efeitos Climáticos Visuais** no pet (chuva com guarda-chuva, calor/sol, frio com cachecol, noite estrelada).
  4. **Cotações BRL:** Dólar, Euro e Bitcoin em tempo real (AwesomeAPI com fallback Frankfurter/CoinGecko).
  5. **Foco, Tarefas & Hidratação:** Pomodoro direto no notebook, integrado a metas de água e tarefas.
  6. **Estúdio Criativo & Cápsula Diária:** compositor procedural de melodias chiptune e **Relatório Diário / Cápsula de Memórias** persistido por pet.
- **Mini-Terminal `/comandos`:** `/ajuda`, `/noticias`, `/clima [cidade]`, `/dolar`, `/saude`, `/foco [min]`, `/tocar`, `/relatorio`, `/mochila`, `/pegar <item>`, `/guardar <item>` e `/moedas`.

### Economia Pesticoins, Loja do Pet & Sincronização 2 Vias
- **Loja de Pesticoins (`core/shop.py`):** ganhe moedas interagindo, concluindo tarefas/foco/mini-games e organizando itens para desbloquear brinquedos físicos, itens climáticos (Guarda-Chuva e Cachecol), Efeito Partículas Estelares e **5 temas visuais para o Notebook PetOS** (`Clássico`, `Retro Terminal`, `Cyber Neon`, `Pastel Kawaii`, `Edição Ouro`).
- **5 novas conquistas (`28` no total)**, 13 novos ícones vetoriais HD, 6 novos efeitos sonoros retrô e persistência/sincronização 2 vias de `inventory.json`, `shop.json` e `daily_reports.json` no Backup Unificado v2 e no Portal QR LAN (`31` módulos sincronizados em `shared-core.txt`).

## `v3.2.0` (2026-12-05)

### Estabilidade & Persistência (PC & Android)
- **Persistência atômica à prova de corrupção:** lock por caminho (`RLock`), escrita via `mkstemp` + `fsync`, backups `.bak` preservados e arquivamento sem perda de arquivos `.corrompido`; recuperação automática de restaurações interrompidas no `unified_backup.py` com teto de tamanho (`MAX_BUNDLE_BYTES`).
- **Ciclo de vida Win32 & áudio PC:** `SoundEngine` usa arquivos temporários `.wav` com limpeza automática; `tela_cheia()` ignora falsos positivos de Focus Assist (`QUNS_BUSY=2`); cache de 10s para PID/processo; `parar_atalho()` e detecção de tela bloqueada (`sessao_bloqueada()`).
- **Restauração completa de 11 subsistemas** no PC (`restore_unified_bundle`) e recarga única em memória no Android via registro single-writer `_LIVE_BRAINS` + `tick_light()` (eliminando conflitos de gravação entre serviço e activities).
- **Android estável:** `startForeground` chamado antes de qualquer guard de overlay, `dt` real no loop de física, parada de sensores/timers com tela desligada, auto-save a cada 60s e `RoamController` dedicado.

### Segurança, Privacidade & Portal QR Criptografado com Sync 2 Vias
- **Portal LAN criptografado v2:** cifra autenticada `PBKDF2-HMAC-SHA256` + `HMAC-SHA256 CTR` + `Encrypt-then-MAC`, autenticação por desafio-resposta sem PIN em texto puro, anti-replay, auto-desligamento pós-transferência e validação estrita de IP privado `RFC1918` + porta `45820–45890`.
- **Leitor nativo de QR Code no Android (`Camera2` + ZXing `3.5.3`)** com foco/lanterna e decodificação em qualquer rotação para **Puxar do PC** ou **Sincronizar em 2 Vias** (`POST /sync` + `merge_unified_bundles()` sem perda de progresso/XP/memórias).
- **Segredos cifrados em repouso:** Windows DPAPI (`plataforma/secret_store.py`) no PC e `AndroidKeyStore` AES-256-GCM (`SecureKeyStore.java`) no Android.
- **Privacidade reforçada:** visão da tela inspeciona **todas** as janelas visíveis no monitor antes de capturar; títulos sensíveis filtrados no classificador de mídia; `enviar_memorias_nuvem=False` por padrão; `WidgetActionReceiver` não exportado; allow-list estrita de ações no `PetService`; `data_extraction_rules.xml` bloqueando extração em nuvem/ADB.

### Sistema de Ícones Vetoriais HD & Eliminação de Travamentos
- **Ícones vetoriais HD:** 50+ ícones `QPainter` HiDPI em cache no PC (`ui/icons.py`) aplicados em todas as 9 abas da Central, menu de contexto e bandeja; 42 ícones vetoriais em cache no Android (`ActionIcon.java` + `Design.java`) aplicados em todas as telas.
- **Fim de engasgos no PC:** WinRT GSMTC nativo in-process + `MMDeviceEnumerator` persistente (zero subprocessos PowerShell), overlay único click-through para bolinhas de papel (`PaperOverlayWindow`), cache de máscara BFS no `pet_art.py`, cache de monitores, retenção de 90 dias no `timeline.csv`, `save_async()` em thread dedicada e FPS adaptativo (`16ms` ativo ↔ `50ms` ocioso).
- **Fim de engasgos no Android:** `PetView` acelerado por GPU (removido `LAYER_TYPE_SOFTWARE`), `RectF`/`Path` pré-alocados, zero side-effects no `onDraw` e decodificação assíncrona de sprites (`PetArt.loadAsync`) com cache de máscara.

### Reestruturação Modular, Build Moderno & CI
- **Serviços dedicados no PC (`pestinha/services/`):** `FocusTimerService` (Pomodoro sobrevive ao fechar a Central), `ScreenService`, `WindowRegistryService`, `PersistenceService` e `MediaVisionService`.
- **Central modular (`pestinha/ui/plus_hub/`):** 9 abas isoladas com atualização lazy por aba.
- **Fonte única de versão (`VERSION = 3.2.0`)**, `shared-core.txt` + `tools/sync_shared_core.py --check`, `pc/PestinhaPlus.spec` + `tools/build_exe.ps1`, `pc/requirements.lock`.
- **Gradle 9.1.0 + AGP 9.0.1 + Chaquopy 17.2.0** com zero avisos de deprecação e **4 flavors de ABI** (`universal`, `arm64-v8a`, `armeabi-v7a`, `x86_64`) gerando APKs menores por arquitetura.
- **Templates de CI unificados (`docs/ci-templates/`)** prontos para `.github/workflows/`, verificando drift do núcleo compartilhado, testes PC e testes/payload Android.

## `v3.1.1` (2026-04-12)
- Correção da caminhada multi-monitor de ponta a ponta (sem ficar preso na borda entre monitores) e tempo equilibrado por tela.
- Watchdog Win32 64-bit `WS_EX_TOPMOST` + Espiadinha temporária (`8–15s`).

## `v3.1.0` (2026-04-11)
- Mobilidade turbinada (`Calmo / Ativo / Hiperativo`) e novo 17º acessório funcional: **Jetpack Voador** (PC & Android).

## `v3.0.0` (2026-04-10)
- Super Cérebro Neural LIF v4 (`1.340` neurônios / `121.451` sinapses / `358` vias plásticas), audição de todas as saídas de áudio, identificação de mídia, visão híbrida da tela, interação com cursor, balão de fala flutuante e modo Espiadinha.

## `v2.0.0` — `v2.1.0` (2026-04-08)
- Central Pestinha+, Pet Studio, Arte HD com camadas intercambiáveis, Estilingue/Caça-Bugs/Quebra-blocos transparentes, Modo Duo, Teletransporte Wi-Fi LAN, Backup Unificado v2, Chat IA opcional e tela bloqueada.

## `v1.0.0` (2026-04-06)
- Primeira versão independente **Pestinha+** unificando PC Windows e Android (`org.pestinha.plus`) com os 5 pets (Bryan, Jorge, Mimir, Luna e Presidente).
