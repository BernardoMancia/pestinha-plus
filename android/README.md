<div align="center">

# Pestinha+ Android (`v3.2.0`)

**Companheiro virtual flutuante com Super Cérebro Neural LIF v4, leitor nativo de QR Code para puxar e sincronizar com o PC, ícones vetoriais HD, `PetView` acelerado por GPU, mobilidade turbinada e Jetpack Voador.**

`v3.2.0` (`versionCode 30200+`, `org.pestinha.plus`) · Android 8.0+ (API 26–35) · APKs `universal`, `arm64-v8a`, `armeabi-v7a` e `x86_64`

</div>

---

## Novidades da `v3.2.0`

- **Leitor de QR Code Nativo (`Camera2` + ZXing `3.5.3`) + Sync 2 Vias Criptografado:**
  - Abra **Teletransporte & Sync**, toque em **Escanear QR do PC** e aponte para o QR Code na tela do computador para **Puxar o pet** ou **Sincronizar em 2 Vias** (`POST /sync`, mesclando XP, conquistas, memórias e pesos sem perda) sobre Wi-Fi local cifrado (`PBKDF2-HMAC-SHA256` + CTR + Encrypt-then-MAC).
- **Ícones Vetoriais HD em Todo o App:**
  - `ActionIcon` expandido para 42 ícones vetoriais em cache aplicados na tela principal, menu rápido, Teletransporte, Diversão/Arcade, Cérebro/Truques, Chat IA e Leitor QR.
- **Fluidez Máxima sem Travamentos:**
  - `PetView` agora roda com **aceleração por GPU** (removido `LAYER_TYPE_SOFTWARE`), `RectF`/`Path` pré-alocados, zero alocações/side-effects no `onDraw` e carregamento assíncrono de sprites HD (`PetArt.loadAsync`) com cache de máscara.
  - Registro **single-writer** (`_LIVE_BRAINS`) no núcleo Python + `tick_light()` evitando qualquer conflito de gravação entre `PetService` e telas de configuração; parada automática de sensores/timers quando a tela apaga.
- **Segurança & Privacidade:**
  - Chave da API Gemini protegida via **AndroidKeyStore AES-256-GCM** (`SecureKeyStore.java`).
  - `WidgetActionReceiver` não exportado, allow-list estrita de ações no `PetService`, `allowBackup="false"` e `data_extraction_rules.xml`.
- **Build Modernizado (Gradle 9.1.0 + AGP 9.0.1 + Chaquopy 17.2.0) com Flavors por ABI:**
  - Além do APK `universal`, agora há APKs dedicados menores por arquitetura (`arm64-v8a`, `armeabi-v7a`, `x86_64`) contendo somente o runtime Python/NumPy daquela arquitetura.

## Arquiteturas e Instalação

| APK | Para qual aparelho |
|---|---|
| `PestinhaPlus_v3.2.0-arm64-v8a-release.apk` | **Recomendado** — quase todos os celulares Android modernos (64 bits, menor tamanho) |
| `PestinhaPlus_v3.2.0-universal-release.apk` | Compatível com qualquer Android (`arm64-v8a` + `armeabi-v7a` + `x86_64`) |
| `PestinhaPlus_v3.2.0-armeabi-v7a-release.apk` | Aparelhos Android 32 bits mais antigos (experimental) |
| `PestinhaPlus_v3.2.0-x86_64-release.apk` | Emuladores e tablets/Chromebooks x86_64 |

## Documentação e Licença

- Guia de desenvolvimento e compilação: [`README-DEV.md`](README-DEV.md)
- Política de privacidade: [`../PRIVACIDADE.md`](../PRIVACIDADE.md)
- Histórico de versões: [`../CHANGELOG.md`](../CHANGELOG.md)
- Licença: [GNU GPL-3.0-or-later](../LICENSE)
