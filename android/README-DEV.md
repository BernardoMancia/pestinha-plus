# Pestinha+ Android — Desenvolvimento e Build (`v3.3.1`)

Interface nativa Java/Canvas (`org.pestinha.plus`, Android 8.0 / API 26–35) integrada ao núcleo Python LIF v4 compartilhado com o PC via **Chaquopy 17.2.0**.

## Requisitos de Build

- **JDK 21** (ou JDK 17+)
- **Gradle Wrapper 9.1.0** (já incluído em `gradle/wrapper/`)
- **Android Gradle Plugin 9.0.1** + **Chaquopy 17.2.0** (resolvidos automaticamente pelo Gradle)
- **Android SDK Platform 35** e **Build Tools 35.0.0** (`ANDROID_HOME` ou `local.properties`)
- **Python 3.11 + NumPy 1.26.2 + pytest** para os testes da ponte Python

## Versionamento e Núcleo Compartilhado

- A versão (`3.3.1`) é lida automaticamente de [`../VERSION`](../VERSION) pelo `android/app/build.gradle` (`BuildConfig.VERSION_NAME`, `versionCode = 303010 + offset_abi`).
- Os 31 módulos Python compartilhados são listados em [`../shared-core.txt`](../shared-core.txt). Antes de compilar, garanta sincronização com:

```powershell
..\pc\.venv\Scripts\python.exe ..\tools\sync_shared_core.py --check
```

## Comandos de Teste e Compilação

```powershell
# 1. Testes Python do adaptador Android (single-writer + LAN sync)
$env:PYTHONPATH='.;app\src\main\python'
..\pc\.venv\Scripts\python.exe -m pytest tests -q

# 2. Testes unitários JVM + Robolectric (98+ testes)
.\gradlew.bat testUniversalDebugUnitTest --warning-mode all

# 3. Verificar APK Debug universal
.\gradlew.bat verifyDebugPayload

# 4. Compilar e verificar todos os APKs Release (universal, arm64, armeabi, x86_64)
.\gradlew.bat assembleRelease verifyReleasePayload
```

## Flavors de ABI (Chaquopy Oficial)

Para reduzir o tamanho dos APKs individuais removendo wheels Python/NumPy de outras arquiteturas, o `app/build.gradle` usa `flavorDimensions += 'abi'`:

| Flavor | ABI(s) | `versionCode` | Saída Release |
|---|---|---|---|
| `universal` (padrão) | `armeabi-v7a`, `arm64-v8a`, `x86_64` | `303010` | `app/build/outputs/apk/universal/release/app-universal-release.apk` |
| `arm64` | `arm64-v8a` | `303011` | `app/build/outputs/apk/arm64/release/app-arm64-release.apk` |
| `armeabi` | `armeabi-v7a` | `303012` | `app/build/outputs/apk/armeabi/release/app-armeabi-release.apk` |
| `x86_64` | `x86_64` | `303013` | `app/build/outputs/apk/x86_64/release/app-x86_64-release.apk` |

## Assinatura Release

Configure via `android/local.properties` (ignorado pelo Git) ou variáveis de ambiente:
- `RELEASE_STORE_FILE`
- `RELEASE_KEY_ALIAS`
- `RELEASE_STORE_PASSWORD`
- `RELEASE_KEY_PASSWORD`

A keystore pública em `debug-signing.keystore.b64` é usada exclusivamente para builds `debug`.

## Links

- [Apresentação do App](README.md) · [Privacidade](../PRIVACIDADE.md) · [Changelog](../CHANGELOG.md) · [Arquivo histórico upstream (`0.13`–`0.22`)](../docs/upstream-archive/android-versions/)
