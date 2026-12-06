# Privacidade e Segurança — Pestinha+ (PC & Android)

O **Pestinha+** foi projetado com arquitetura **local-first** e **zero telemetria**. Nenhum dado é coletado pelo desenvolvedor, e nenhum servidor central existe.

## 1. O que funciona 100% offline (padrão)

- **Rede Neural LIF v4 (`1.340` neurônios / `121.451` sinapses)**, memórias episódicas, condicionamento, humor, progressão, cuidados, mini-games e Chat Offline rodam integralmente no dispositivo.
- **Armazenamento local:**
  - **PC Windows:** `%LOCALAPPDATA%\PestinhaPlus\memory\` (em desenvolvimento, `pc/memory/`), protegido contra corrupção por gravação atômica + backup `.bak`.
  - **Android:** armazenamento interno privado do aplicativo (`getFilesDir()`), com `allowBackup="false"` e `data_extraction_rules.xml` bloqueando extração via nuvem ou `adb backup`.

## 2. Permissões locais opcionais no PC

Todas podem ser ligadas/desligadas individualmente em **Configurações** ou na aba **Sistema & Consciência**:

- **Audição de saídas do sistema (`ouvir_audio`):** lê apenas picos de volume/batida via Core Audio (`IAudioMeterInformation`), **sem microfone e sem gravar áudio**.
- **Identificação de mídia (`identificar_midia`):** lê metadados locais de reprodução via WinRT GSMTC nativo e sessões WASAPI em processo. Títulos sensíveis (bancos, senhas, abas anônimas/InPrivate, 2FA, login) são filtrados e descartados automaticamente.
- **Visão local da tela (`visao_tela_local`):** calcula apenas estatísticas leves (brilho, saturação, delta de cena). Antes de qualquer leitura, verifica **todas as janelas visíveis no monitor** e bloqueia automaticamente se qualquer janela sensível (bancos, gerenciadores de senha, navegadores em modo privado, `.env`, checkout/Pix/2FA) estiver visível.
- **Rotina (`rotina`):** grava `memory/timeline.csv` apenas com hora, categoria de atividade e tempo ocioso (retenção automática de 90 dias). Nunca grava URLs, documentos ou teclas digitadas.
- **Cursor real (`brincar_cursor_real`):** desligado por padrão; só atua com usuário ocioso `>= 1.2s`, sessão desbloqueada e fora de jogos, tela cheia, bancos e gerenciadores de senha.

## 3. Recursos de rede 100% opcionais (opt-in)

1. **Teletransporte & Sincronização LAN PC ↔ Android (Wi-Fi local, sem nuvem):**
   - Comunicação direta apenas na rede local (`RFC1918` + faixa de porta restrita `45820–45890`), sem nuvem.
   - Autenticação por **desafio-resposta HMAC-SHA256** (o PIN nunca trafega em texto puro), proteção contra replay, bloqueio após tentativas inválidas, encerramento automático após uso único e payload cifrado com **PBKDF2-HMAC-SHA256 + CTR + Encrypt-then-MAC (`v2`)**.
   - A câmera no Android (`CAMERA`) é solicitada **somente** quando você abre o leitor de QR Code na tela de Teletransporte.
2. **Chat IA / Visão Multimodal (desligados por padrão):**
   - **Ollama / Servidor Local:** comunica-se apenas com `localhost`/URL local escolhida.
   - **Gemini API:** só envia requisições se você configurar manualmente sua própria API key.
   - **Proteção de chaves:** a Gemini API key é cifrada em repouso via **Windows DPAPI** (`CryptProtectData`) no PC e **AndroidKeyStore AES-256-GCM** no Android.
   - **Proteção de memórias pessoais (`enviar_memorias_nuvem`):** desligado por padrão — fatos pessoais e memórias do pet **não** são enviados a APIs na nuvem a menos que você autorize explicitamente.
3. **Recursos Online Diretos do PetOS (sem conta, sem API key, sem telemetria):**
   - **Notícias em Português (`noticias_ptbr`):** consulta diretamente via HTTPS os feeds RSS PT-BR escolhidos (16 veículos brasileiros oficiais e feeds HTTPS personalizados). Nenhum proxy ou servidor do desenvolvedor intermedeia o acesso; proteção anti-XXE e limite de 1 MB por feed.
   - **Clima em Tempo Real (`clima_tempo_real`):** envia apenas o nome da cidade digitada ou coordenadas da cidade escolhida diretamente à API pública Open-Meteo (HTTPS, sem GPS automático e sem rastreamento).
   - **Cotações de Mercado (`cotacoes_mercado`):** consulta diretamente via HTTPS as cotações públicas de Dólar, Euro e Bitcoin em BRL (AwesomeAPI / Frankfurter / CoinGecko).
   - **Monitor de Saúde do Dispositivo (`monitor_saude_pc`):** lê apenas métricas locais de CPU, RAM, disco, bateria e temperatura — nunca sai do dispositivo.
   - **Controle Individual:** cada um dos recursos acima, bem como a **Mochila Autônoma (`mochila_autonoma`)** e os **Efeitos Climáticos (`efeitos_climaticos`)**, pode ser ativado ou desativado individualmente em **Configurações**.

## 4. Controle total e exclusão

- **Atalho de Pânico no PC (`Ctrl + Alt + Shift + B`):** recolhe e desativa o pet imediatamente.
- **Apagar dados:** em **Configurações**, você pode apagar apenas o histórico de rotina ou apagar toda a pasta de memória local.
