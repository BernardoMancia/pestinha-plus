<div align="center">

# Pestinha+ Android (`v3.3.1`)

**Companheiro virtual flutuante com Mochila Autônoma, Radar de Notícias 100% PT-BR, Notebook PetOS + Terminal `/comandos`, Loja de Pesticoins, Efeitos Climáticos, Super Cérebro Neural LIF v4 e leitor nativo de QR Code para sincronizar com o PC.**

`v3.3.1` (`versionCode 303010+`, `org.pestinha.plus`) · Android 8.0+ (API 26–35) · APKs `universal`, `arm64-v8a`, `armeabi-v7a` e `x86_64`

</div>

---

## Novidades da `v3.3.0`

- **Radar de Notícias 100% em Português (PT-BR):**
  - 16 fontes brasileiras oficiais verificadas (g1, Agência Brasil, BBC News Brasil, InfoMoney, Money Times, Livecoins, Tecnoblog, Canaltech, IGN Brasil e ge) em 9 categorias, com suporte a descompressão `gzip` e zero feeds em inglês.
- **Notebook PetOS & Mini-Terminal `/comandos` (`PetComputerActivity`):**
  - Jornal PT-BR, Saúde do Celular (bateria, temperatura, RAM e armazenamento), Clima em tempo real (Open-Meteo PT-BR com efeitos visuais de chuva/guarda-chuva, sol/calor e frio/cachecol no `PetView`), Cotações BRL (USD/EUR/BTC), Foco/Tarefas e Estúdio Criativo (melodias chiptune + Relatório Diário / Cápsula de Memórias).
- **Mochila Autônoma, Novos Brinquedos & Loja de Pesticoins (`BackpackShopActivity`):**
  - O pet pega e guarda itens sozinho (com trava individual por item), persegue **Ponteiro Laser** e **Petisco Arremessável**, toca **Caixa de Música** e equipa 5 temas de notebook comprados com Pesticoins — tudo sincronizado em 2 vias com o PC via Portal QR!
- **Base `v3.2.0` mantida:** Leitor QR nativo (`Camera2` + ZXing), 54 ícones vetoriais HD, `PetView` GPU, `AndroidKeyStore` AES-256-GCM e 4 APKs por ABI.

## Arquiteturas e Instalação

| APK | Para qual aparelho |
|---|---|
| `PestinhaPlus_v3.3.1-arm64-v8a-release.apk` | **Recomendado** — quase todos os celulares Android modernos (64 bits, menor tamanho) |
| `PestinhaPlus_v3.3.1-universal-release.apk` | Compatível com qualquer Android (`arm64-v8a` + `armeabi-v7a` + `x86_64`) |
| `PestinhaPlus_v3.3.1-armeabi-v7a-release.apk` | Aparelhos Android 32 bits mais antigos (experimental) |
| `PestinhaPlus_v3.3.1-x86_64-release.apk` | Emuladores e tablets/Chromebooks x86_64 |

## Documentação e Licença

- Guia de desenvolvimento e compilação: [`README-DEV.md`](README-DEV.md)
- Política de privacidade: [`../PRIVACIDADE.md`](../PRIVACIDADE.md)
- Histórico de versões: [`../CHANGELOG.md`](../CHANGELOG.md)
- Licença: [GNU GPL-3.0-or-later](../LICENSE)
