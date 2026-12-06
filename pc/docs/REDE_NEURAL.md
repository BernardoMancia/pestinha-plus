# A rede neural do pet

> Gerado por `ferramentas/gerar_doc_rede.py` a partir do código. Não edite à mão: rode o script.

A rede tem **1340 neurônios** de integração e disparo com vazamento (LIF), **121451 sinapses**, **41 canais sensoriais**, **16 populações de interneurônios** e **20 populações motoras**.

## Como o sinal anda

```text
computador e você ──► sentidos (0..1) ──► neurônios sensoriais (Poisson, com habituação)
                                               │
                                               ▼
                                   interneurônios (foco, curiosidade, raiva...)
                                               │
                                               ▼
            motores de expressão (corpo, emoção)    motores de decisão (sentar, fugir...)
                     │                                        │
                     ▼                                        ▼
          tom motor, olhar, emoção               limiares em Hz ou frequência = taxa × ganho
```

- **Habituação:** cada canal perde eficácia a cada disparo (`d`) e recupera em `tau_rec` segundos.
- **Temperamento:** `pets/*.json` multiplica as sinapses que saem dos sentidos (o mesmo estímulo pesa diferente em cada pet).
- **Inibição lateral:** motores competem só dentro do seu grupo (expressão com expressão, decisão com decisão).
- **Aprendizado por carinho:** regra de três fatores entre canais sensoriais e PLAYFUL/CALM/FRUSTRATION/GLOOM, com recompensa (+ carinho, − dispensa e castigo).
- **Condicionamento:** Rescorla–Wagner fora da rede (`core/conditioning.py`); a força prevista entra como `ANTICIPATE` (cutucada/arraste) e `ANTECIPA_PLACA` (cantinho).

## Canais sensoriais

| Canal | Nome no monitor | Habitua (d / tau_rec) | O que é |
|---|---|---|---|
| `MOTION` | movimento | 0.0004 / 600 s |  |
| `TYPING` | digitação | 7e-05 / 1200 s |  |
| `NOVELTY` | novidade | 0.0004 / 900 s |  |
| `SILENCE` | silêncio | não |  |
| `WORK` | trabalho | 7e-05 / 1200 s |  |
| `PLAY` | jogo | 0.0001 / 900 s |  |
| `SOUND` | áudio / música | 7e-05 / 1200 s |  |
| `SOCIAL` | social | 8e-05 / 900 s |  |
| `WEB` | navegador | 8e-05 / 900 s |  |
| `FATIGUE` | cansaço | não |  |
| `POKE` | cutucada | 0.0009 / 150 s |  |
| `DRAG` | arraste | 0.0002 / 600 s |  |
| `DISMISS` | dispensa | 5e-05 / 1800 s |  |
| `LONELY` | solidão | não |  |
| `CARESS` | carinho | não |  |
| `ANTICIPATE` | antecipação | não |  |
| `TOY_NEAR` | bolinha perto | não |  |
| `TOY_TAKEN` | bolinha levada | 0.0002 / 600 s |  |
| `THROW` | arremesso | 0.0008 / 300 s |  |
| `IMPACT` | batida | 0.0002 / 600 s |  |
| `BOREDOM` | tédio | não |  |
| `PEDIDO` | pedido de trabalho | não |  |
| `PRESO` | preso no canto | 0.0004 / 900 s |  |
| `LEMBRA_FUGA` | lembra de fugas | não |  |
| `RECUSA` | recusou pedido | não |  |
| `PLACA` | placa do castigo | 0.0001 / 1200 s |  |
| `ANTECIPA_PLACA` | antecipa o canto | não |  |
| `VISITA` | visita no canto | não |  |
| `RECEIO` | receio de fugir | não |  |
| `RANCOR` | rancor | não |  |
| `HUMOR` | humor | 0.0001 / 900 s |  |
| `TRUQUE` | truque aprendido | não |  |
| `ROTINA` | rotina esperada | não |  |
| `MADRUGADA` | madrugada | não |  |
| `JOGO_ATIVO` | mini-game ativo | 8e-05 / 900 s |  |
| `CONQUISTA` | conquista | não |  |
| `MEDIA_MUSIC` | música tocando | 8e-05 / 900 s |  |
| `MEDIA_VIDEO` | vídeo youtube | 0.0001 / 900 s |  |
| `MEDIA_VOICE` | áudio zap/tg | 0.00012 / 600 s |  |
| `SCREEN_SCENE` | visão da tela | 0.00015 / 600 s |  |
| `CURSOR_PLAY` | brincar cursor | 0.0002 / 450 s |  |

## Interneurônios

| População | Nome no monitor | Tipo | Neurônios | Entradas (peso) |
|---|---|---|---:|---|
| `ALERT` | alerta | excitatória | 36 | MOTION (+0.14), ANTICIPATE (+0.12), ANTECIPA_PLACA (+0.12), IMPACT (+0.10), POKE (+0.08), NOVELTY (+0.06), DRAG (+0.06), TOY_TAKEN (+0.06), CALM (−0.06), THROW (+0.05), TIRED (−0.05), QUIET (−0.04), INHIB (−0.04), PRESO (+0.04), PLAY (+0.03), DISMISS (+0.03), TYPING (+0.02), PLACA (+0.02) |
| `FOCUS` | foco | excitatória | 36 | WORK (+0.14), PEDIDO (+0.12), QUIET (−0.08), TYPING (+0.05), INHIB (−0.03) |
| `CURIOUS` | curiosidade | excitatória | 36 | BOREDOM (+0.12), NOVELTY (+0.10), DRAG (+0.07), WEB (+0.06), TOY_NEAR (+0.06), POKE (+0.05), ALERT (+0.05), QUIET (−0.05), SOCIAL (+0.04), GLOOM (−0.04), TIRED (−0.04), THROW (+0.03), INHIB (−0.03) |
| `PLAYFUL` | brincadeira | excitatória | 32 | TOY_NEAR (+0.10), BOREDOM (+0.09), PLAY (+0.08), POKE (+0.08), THROW (+0.08), GLOOM (−0.06), DRAG (+0.05), CARESS (+0.05), FRUSTRATION (−0.05), TIRED (−0.05), INHIB (−0.03), SOUND (+0.02) |
| `CALM` | calma | excitatória | 32 | CARESS (+0.07), SOUND (+0.06), FRUSTRATION (−0.06), VISITA (+0.05), WORK (+0.03), SILENCE (+0.03) |
| `TIRED` | cansaço | excitatória | 28 | FATIGUE (+0.08), SILENCE (+0.06) |
| `QUIET` | quietude | inibitória | 28 | SILENCE (+0.08), FATIGUE (+0.03), LONELY (+0.03) |
| `INHIB` | inibição | inibitória | 48 | ALERT (+0.10), FOCUS (+0.06), CURIOUS (+0.06), PLAYFUL (+0.06), FRUSTRATION (+0.04) |
| `FRUSTRATION` | frustração | excitatória | 28 | RECUSA (+0.25), CARTAZ (−0.20), DISMISS (+0.12), TOY_TAKEN (+0.10), PRESO (+0.10), IMPACT (+0.06), RANCOR (+0.04), DRAG (+0.03), CALM (−0.03) |
| `GLOOM` | desânimo | excitatória | 28 | TOY_TAKEN (+0.10), VISITA (−0.10), LONELY (+0.08), PLAYFUL (−0.05), RECUSA (+0.05), RECEIO (+0.04), DISMISS (+0.03), TIRED (+0.03), IMPACT (+0.02) |
| `DOPAMINE` | dopamina | excitatória | 28 |  |
| `HIPPO` | hipocampo | excitatória | 32 |  |
| `WIT` | córtex de humor | excitatória | 28 |  |
| `ASSOC` | córtex associativo | excitatória | 28 |  |
| `EMPATHY` | vínculo / empatia | excitatória | 20 |  |
| `IMPULSE_CTRL` | autocontrole | inibitória | 20 |  |

## Motores

| Motor | Grupo | Nome no monitor | Entradas (peso) | Para que serve |
|---|---|---|---|---|
| `STARTLE` | expressão | susto | ALERT (+0.50), INHIB (−0.08) |  |
| `WATCH` | expressão | observar | FOCUS (+0.35), ALERT (+0.20), VISITA (+0.20), CURIOUS (+0.12), INHIB (−0.08), ANTICIPATE (+0.05) |  |
| `WANDER` | expressão | passear | CURIOUS (+0.35), FOCUS (−0.20), INHIB (−0.08) |  |
| `CHEER` | expressão | alegria | PLAYFUL (+0.70), INHIB (−0.08) |  |
| `SETTLE` | expressão | sossego | CALM (+0.50) |  |
| `DROWSE` | expressão | sonolência | TIRED (+0.30), CALM (+0.05) |  |
| `ANGRY` | expressão | raiva | FRUSTRATION (+0.55), ALERT (+0.05), INHIB (−0.04) |  |
| `SAD` | expressão | tristeza | GLOOM (+0.45) |  |
| `SENTAR` | decisão | sentar no notebook | GLOOM (−0.60), PEDIDO (+0.55), FOCUS (+0.45), PLAYFUL (−0.40), FRUSTRATION (−0.35), PRESO (−0.30), RANCOR (−0.30), CURIOUS (−0.25), ALERT (−0.10) |  |
| `FUGIR` | decisão | fugir do canto | RECEIO (−0.40), FRUSTRATION (+0.35), LEMBRA_FUGA (+0.30), CALM (−0.30), ANTECIPA_PLACA (+0.15), BOREDOM (+0.15) |  |
| `CARTAZ` | decisão | colar cartaz | FRUSTRATION (+0.25), CALM (−0.20) |  |
| `CANTO` | decisão | ir para o cantinho | GLOOM (+0.50), TIRED (+0.05) |  |
| `TRAVESSURA` | decisão | aprontar | PLACA (−0.60), GLOOM (−0.50), BOREDOM (+0.30), CALM (−0.30), CURIOUS (+0.20), RANCOR (+0.15), PLAYFUL (+0.12) |  |
| `PAPEL` | decisão | atirar papel | FRUSTRATION (+0.40), CALM (−0.40) |  |
| `ACEITAR` | decisão | aceitar o castigo | CALM (+0.45), FRUSTRATION (−0.40), CARESS (+0.30), RANCOR (−0.20), VISITA (+0.08) |  |
| `DANCAR` | expressão | dançar / karaokê |  |  |
| `BRINCAR_NINJA` | expressão | modo ninja |  |  |
| `PIADA` | expressão | soltar piada |  |  |
| `HIDE_BEHIND` | expressão | espiar atrás |  |  |
| `CURSOR_POKE` | expressão | cutucar cursor |  |  |

## Decisões pela rede

Os motores de decisão viram comportamento assim (valores em `pestinha/ajustes.py`):

| Decisão | Regra |
|---|---|
| Sentar no notebook | `SENTAR` ≥ 6 Hz senta; < 3 Hz levanta (histerese). |
| Fugir do cantinho | `FUGIR` acima de 2 Hz enche a vontade; 300 Hz·s a enchem (um pico não basta). |
| Perdoar o castigo | `ACEITAR` acima do limiar em `mind/castigo_ctl.py` (`LIMIAR_PERDAO_HZ`): sai sozinho, sem contar fuga. |
| Ir para o cantinho | `CANTO` ≥ 3 Hz. |
| Travessuras | por segundo: taxa de `TRAVESSURA` × 0.002. |
| Cartazes do castigo | por segundo: taxa de `CARTAZ` × 0.5 (cada um fica ao menos 8 s). |
| Bolinhas de papel | por segundo: taxa de `PAPEL` × 0.05 (só na revolução). |

Regras que ainda não são da rede: as condições do corpo (dormindo, segurado, no ar), os estágios do protesto (acúmulo com limiar), o sono pela energia e a escolha do tipo de travessura (memória episódica).
