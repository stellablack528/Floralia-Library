# Floralia Library · 花与书页

[简体中文](README.md) · **English** · [Live demo](https://stellablack528.github.io/Floralia-Library/demo.html?lang=en)

<div align="center">
  <img src="assets/floral-header.webp" alt="Watercolor botanical illustration" width="560">

  **Where flowers bloom, stories unfold.**

  A botanical and literary library powered by computer vision.

  [Explore the demo](https://stellablack528.github.io/Floralia-Library/demo.html?lang=en) · [Open the application](https://stellablack528.github.io/Floralia-Library/) · [Report an issue](https://github.com/stellablack528/Floralia-Library/issues/new/choose)
</div>

## What is Floralia?

Floralia brings flower identification, botanical knowledge and literature into one bilingual reading experience. A plant photograph can lead to a botanical profile, sourced cultural notes, a personal collection and a downloadable flower letter. The project explores practical model training, lightweight inference, interpretability and knowledge management.

## Explore two editions

| Capability | Public web demo | Full local edition |
| --- | --- | --- |
| Plant atlas | 1,000 searchable plant entries and 42 curated bilingual folios | Same collection |
| Identification | Three sample experiences; optional 25-category Bloom 25 ONNX inference using an existing compatible model | BioCLIP reference gallery for 42 collection categories and a 1,000-species zero-shot dictionary; optional Bloom checkpoint |
| Explainability | Recorded lily-of-the-valley Top-3 and Grad-CAM sample | Grad-CAM with a configured Bloom model |
| Personal ledger | Discoveries, favorites, notes, history and JSON backup | Same local reader experience |
| Documents and knowledge | Published botanical and literary records | SQLite knowledge database, review and publishing tools; optional MinerU parsing |

**Current release: v1.0.0-beta.2.** The public demo does not distribute Bloom 25 weights and does not pretend to run live inference when replaying recorded samples. The 1,000-entry atlas is not equivalent to 1,000 fully reviewed plant profiles or a measured 1,000-class accuracy guarantee. Of the 1,000 entries, 891 have botanical information and 624 have both biological traits and morphology.

The offline plant lookup is available as a standalone package. [Query guide](skills/floralia-botany/README.md) · [Release notes](docs/release-v1.0.0-beta.2.md)

## Screenshots

### Identification and explainability

![Recorded lily-of-the-valley recognition result](docs/screenshots/identify-sample.png)

The recorded sample reports lily-of-the-valley as Top-1, with a score of 97.2%. The photograph is by Troi Perkins ([iNaturalist observation](https://www.inaturalist.org/observations/367568082), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Grad-CAM provides a class-specific visual explanation of the model input; it is not proof of a correct identification.

### Bilingual botanical folio

![Lily-of-the-valley botanical folio](docs/screenshots/lily-folio.png)

### A personal flower letter

<img src="docs/screenshots/flower-letter-android.png" alt="Lotus flower-letter preview in an Android-sized viewport" width="380">

## Quick start

### 1. Try online without installing anything

Open the [live demo](https://stellablack528.github.io/Floralia-Library/demo.html?lang=en), enter the application as a guest and choose English in the navigation. Replay the lily sample, compare peach and plum blossoms, or make a lotus flower letter. You can also browse the plant atlas and use the local ledger.

### 2. Serve the public edition locally

```bash
git clone https://github.com/stellablack528/Floralia-Library.git
cd Floralia-Library
python src/serve_browser_trial.py --port 8000
```

Open `http://127.0.0.1:8000/demo.html?lang=en`. The static edition needs no JavaScript build tool. For the optional ONNX trial, use the dedicated [browser trial guide](docs/browser-trial.md).

### 3. Run the full local edition

Use Python 3.12 and prepare BioCLIP dependencies and upstream model files. From the project directory, Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\start.bat --install-deps --download-model
```

macOS / Linux:

```bash
python3.12 -m venv .venv
sh start.sh --install-deps --download-model
```

The default local address is `http://127.0.0.1:8501/`. Model downloads can be large. The launcher builds missing indexes; the full service binds to loopback only. Bloom 25 is optional and requires a compatible checkpoint plus its checksum. See the [full installation guide](docs/beta-quickstart.md), [model documentation](docs/model.md) and [troubleshooting](docs/windows-cpu.md).

## Models and experiments

The project uses Oxford Flowers17 for controlled transfer-learning and knowledge-distillation experiments, followed by a 25-category extension with curated iNaturalist images. ResNet18 is the teacher architecture; MobileNetV3-Small is the lightweight student. Distillation did not consistently improve the student in the five-seed validation comparison, so the deployed model is selected from measured experiments instead of assuming distillation is beneficial.

| Held-out evaluation | Model | Top-1 | Top-3 |
| --- | --- | ---: | ---: |
| Oxford Flowers17, official split 1, 340 original images | Bloom 1.0 | 321/340 (94.4%) | 336/340 (98.8%) |
| Same Oxford test images | Bloom 25 | 323/340 (95.0%) | 336/340 (98.8%) |
| 111 held-out iNaturalist images, 8 additional categories | Bloom 25 | 90/111 (81.1%) | 105/111 (94.6%) |

These results are specific to the stated datasets and splits. They are not a live-world or all-species accuracy claim. See [Flowers17 experiments](docs/model.md), [Bloom 25 evaluation](docs/bloom25.md), and [BioCLIP routing calibration](docs/routing_calibration.md).

## Architecture and technology

| Layer | Technology |
| --- | --- |
| Interface | HTML, CSS, vanilla JavaScript, hash routing, PWA/service worker |
| Local inference | Python, PyTorch, torchvision, Pillow, BioCLIP |
| Browser inference | ONNX Runtime Web (optional compatible model) |
| Interpretability | Class-specific Grad-CAM |
| Knowledge base | SQLite, published JSON atlas and sourced folios |
| Personal data | IndexedDB reader ledger; local browser account/session storage |
| Document handling | Optional MinerU parsing; local review and publishing |

```mermaid
flowchart TD
    U[Reader] --> W[Web interface]
    W --> A[Published atlas and folios]
    W --> L[Local reader ledger]
    W --> S[Recorded sample replay]
    W --> O[Optional ONNX inference]
    W --> P[Local Python service]
    P --> B[Bloom and BioCLIP inference]
    P --> K[(SQLite knowledge base)]
    K --> A
    B --> A
```

The public site needs no account server. Local accounts and ledgers are scoped to the browser origin and are not synchronized to the cloud. Use the export/import feature to move reader data.

## Repository guide

| Path | Purpose |
| --- | --- |
| `index.html`, `css/`, `js/` | Application UI, routing and browser data |
| `demo.html`, `css/demo.css`, `js/demo.js` | Public demonstration and language selection |
| `js/taxa/` | Published 1,000-species atlas index and detail shards |
| `assets/` | Botanical photos, credited samples and UI artwork |
| `src/` | Local inference, training, knowledge management and publishing |
| `data/`, `knowledge/` | Catalog and source records |
| `tests/` | Functional and evaluation checks |
| `docs/` | Setup, experiments, data provenance and validation |

## Documentation and feedback

- [Quick start and third-party credits](docs/beta-quickstart.md)
- [Knowledge sources and coverage](docs/knowledge.md)
- [Database design](docs/database.md)
- [MinerU document parsing](docs/mineru.md)
- [Beta validation](docs/beta-validation.md)
- [Changelog](CHANGELOG.md)

Feedback and reproducible issue reports are welcome, especially incorrect identifications, accessibility problems and setup failures. [Open an issue](https://github.com/stellablack528/Floralia-Library/issues/new/choose).

## License

Source code is released under the [MIT License](LICENSE). Botanical photographs, literary extracts, datasets and model weights retain their respective source licenses. Check the attribution and model documentation before reusing them.
