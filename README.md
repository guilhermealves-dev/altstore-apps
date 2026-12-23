# GAD Apps - Fonte privada de aplicativos IOS 📱

Repositório de distribuição dos meus aplicativos para iOS via **Feather** ou **SideStore**.

---

## 🚀 Como adicionar a Fonte no iPhone (Feather / SideStore)

1. No seu iPhone, abra o **Feather** ou **SideStore**.
2. Vá até a aba **Sources** (Fontes) e toque no botão **`+`** (ou use os botões **Adicionar ao Feather** / **Adicionar ao SideStore** na página web).
3. Cole a seguinte URL:
   ```text
   https://guilhermealves-dev.github.io/altstore-apps/apps.json
   ```
4. Pronto! A fonte **GAD Apps** aparecerá com os aplicativos disponíveis para assinar com seu certificado e instalar diretamente no iPhone.

---

## 📦 Aplicativos no Catálogo

### 💊 MedMinder
* **Versão**: 1.0.9
* **Compatibilidade**: iOS 16.0+
* **Descrição**: Lembrete e rastreador inteligente de medicamentos em Português (pt-BR). Linha do tempo visual Today (Manhã, Tarde, Noite, Madrugada), personalização visual com formas e cores de pílulas, controle de armário com aviso de estoque baixo e taxa de adesão ao tratamento 100% offline.

### 🕶️ Spy Video Recorder
* **Versão**: 1.0.0
* **Compatibilidade**: iOS 16.0+
* **Descrição**: Gravador de vídeo discreto com tela preta pura (OLED Pitch Black), delay de 3 segundos com 3 pulsos de vibração física, parada imediata com vibração longa, suporte a botões de volume físicos, câmera frontal e traseira, e cofre privado fora do app Fotos, acessível só com Face ID.

### 🔴 YTPlus
* **Versão**: 21.13.6 (YTLite v5.2b4)
* **Compatibilidade**: iOS 16.0+
* **Descrição**: YouTube oficial com tweak YouTube Plus (YTLite v5.2b4). Bloqueio completo de anúncios e banners, reprodução em segundo plano (background playback), Picture-in-Picture nativo (YouPiP), retorno do contador de dislikes (Return YouTube Dislike), suporte a resolução 4K (YTUHD & YouQuality) e correção de proporção sem cortes de tela (DontEatMyContent).

---

## 🤖 Atualização automática do MedMinder

A entrada do **MedMinder** (`apps.json`, `index.html` e este README) é sincronizada automaticamente com a release publicada mais recente do repositório `ios-medminder` pela Action **Update MedMinder in source** (`.github/workflows/update-medminder-source.yml`), que roda a cada 6 horas e também pode ser disparada manualmente na aba **Actions** — no disparo manual é possível informar as notas da versão nova. O script `scripts/update_medminder.py` lê versão, build, data UTC, tamanho e URL do IPA da release, preserva o histórico de versões e não altera os demais apps; se nada mudou, nenhum commit é criado. Para conferir localmente sem escrever nada: `python3 scripts/update_medminder.py --dry-run`. Testes: `python3 scripts/test_update_medminder.py`.

---

## ⚠️ Aviso

Fonte privada de aplicativos iOS, destinada exclusivamente a uso pessoal. A instalação e o uso são de responsabilidade exclusiva do usuário, inclusive quanto à legislação aplicável.
