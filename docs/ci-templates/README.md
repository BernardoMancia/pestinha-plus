# Templates de CI (GitHub Actions)

Estes 3 workflows prontos validam automaticamente o repositório **Pestinha+** no GitHub Actions:

- [`shared-core-drift.yml`](shared-core-drift.yml) — executa `python tools/sync_shared_core.py --check` garantindo que os 27 módulos Python compartilhados entre `pc/` e `android/` permaneçam idênticos.
- [`pc-tests.yml`](pc-tests.yml) — executa `pyflakes`, `pytest -q` (Qt headless) e build opcional do `.exe` portátil via `tools/build_exe.ps1`.
- [`android.yml`](android.yml) — executa testes da ponte Python Android, física de inclinação, `testUniversalDebugUnitTest` (Gradle 9) e `verifyDebugPayload`.

## Como ativar no GitHub

Quando autenticado com uma credencial GitHub que possua o escopo `workflow` (ex.: `gh auth refresh -s workflow` ou upload direto pela interface web do GitHub), mova ou copie os 3 arquivos `.yml` para `.github/workflows/` na raiz do repositório.
