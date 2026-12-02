# Pestinha+ (`v1.0.0`) — Android & PC

Edição evoluída e independente baseada em [duOCELOT/pestinha-duOCELOT](https://github.com/duOCELOT/pestinha-duOCELOT) e [mille-okws/pestinha](https://github.com/mille-okws/pestinha), sob licença **GNU GPL-3.0-or-later**.

## Estrutura

- **[`android/`](android/)** — Aplicativo Android nativo (`org.pestinha.plus`, instalável lado a lado com o Pestinha original `org.pestinha.android`), com Java/Canvas + núcleo Python via Chaquopy.
- **[`pc/`](pc/)** — Aplicativo Desktop (`PestinhaPlus.exe`) para Windows/macOS/Linux em Python 3.11+ / PySide6.
- **[`scripts/audit_git_commit.py`](scripts/audit_git_commit.py)** — Auditor automático de segurança pré-commit (impede envio de tokens, senhas, keystores, `memory/` ou binários indevidos).

## Novidades do Pestinha+ (`v1.0.0`)

- **Paridade completa PC ↔ Android:** 5 personagens nativos (*Bryan, Jorge, Mimir, Luna, Presidente*), cuidados (fome/saúde/conforto), rotina (Pomodoro/foco, água, tarefas) e seletor visual de cores.
- **Acessórios em camadas combináveis + Efeitos Visuais:** múltiplos itens simultâneos, partículas interativas (corações, faíscas, estrelas, portal) e ciclo dia/noite sutil.
- **Estilingue Transparente + Quebra-blocos (Android & PC):** novo mini-game de estilingue sobre os apps/desktop e Quebra-blocos transparente no PC.
- **Teletransporte & Sync PC ↔ Android (Wi-Fi Local):** servidor HTTP efêmero na LAN com PIN de 6 dígitos e QR Code (modos *Teletransportar* com portal e *Sincronizar*), sem nuvem.
- **Pet Studio (Criador de Pets):** crie personagens ilimitados com cores, acessórios, frases e sliders de temperamento da rede LIF pela interface.
- **XP, Níveis, 16 Conquistas & Acessórios Desbloqueáveis:** coroa, fone gamer, chapéu de mago, óculos escuros e aura neon + Diário de Evolução.
- **Áudio Procedural Retrô:** sintetizador chiptune leve sem arquivos pesados (com volume e mudo).
- **Modo Duo:** dois pets ativos simultaneamente interagindo entre si na tela.
- **Chat Inteligente Opcional (Opt-in):** desligado por padrão; suporta Gemini API (BYOK), Ollama/OpenAI local e fallback offline pela personalidade do pet.
- **Backup Unificado v2 + Widget Android + Tema Claro/Escuro.**

## Licença

[GNU General Public License v3.0 or later (GPL-3.0-or-later)](android/LICENSE).
