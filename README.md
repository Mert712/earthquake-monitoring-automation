# Global Earthquake Monitoring & Risk Classification Automation

A **zero-dependency** Python 3 CLI automation tool that fetches live seismic event data from the **USGS (United States Geological Survey) GeoJSON REST API**, classifies earthquakes into risk tiers using object-oriented polymorphism, exports categorized CSV reports, and archives previous summary files automatically.

![Python](https://img.shields.io/badge/Python-3.x-blue)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-brightgreen)
![API](https://img.shields.io/badge/API-USGS%20GeoJSON-orange)
![Tests](https://img.shields.io/badge/Tests-unittest-lightgrey)

---

## Features

- **Real-Time Data Retrieval:** Connects to the public USGS Earthquake API (`urllib.request`) with no API key or `pip install` required.
- **Interactive Input Validation:** Prompts for minimum magnitude, maximum event count, and optional region filter with safe validation loops.
- **OOP Risk Classification (Polymorphism):**
  - Base class `DepremKaydi`
  - Subclasses `DusukRiskDeprem` (Low Risk), `OrtaRiskDeprem` (Medium Risk), and `YuksekRiskDeprem` (High Risk) override `risk_seviyesi()` and `oneri_mesaji()` for tailored outputs.
- **Automated Reporting & Archiving:**
  - Writes categorized CSV files under `cikti_raporlari/Dusuk_Risk/`, `Orta_Risk/`, and `Yuksek_Risk/`.
  - Generates timestamped plain-text summary reports (`ozet_rapor_*.txt`) and moves older summaries into `cikti_raporlari/arsiv/`.
- **Resilient Error Handling:** Custom exception hierarchy (`DepremOtomasyonHatasi`, `ApiBaglantiHatasi`, `VeriDogrulamaHatasi`) handles HTTP/network errors, timeouts, malformed JSON, invalid records, and filesystem `OSError` gracefully.
- **Unit Test Coverage:** Includes mocked API, validation, model, and reporting tests via Python's built-in `unittest`.

---

## Project Structure

```text
earthquake-monitoring-automation/
├── main.py              # CLI entry point, input validation, and orchestration
├── api_istemcisi.py     # USGS GeoJSON REST API client (UsgsDepremIstemcisi)
├── modeller.py          # DepremKaydi base class & polymorphic risk subclasses
├── raporlayici.py       # CSV exporter, summary generator & archive manager
├── hata_yonetimi.py     # Custom exception hierarchy
├── test_otomasyon.py    # Unit test suite (unittest + mock)
├── .gitignore
└── README.md
```

---

## Getting Started

### Prerequisites
- Python 3.8+ (no external packages needed)

### Run the Automation

```bash
git clone https://github.com/Mert712/earthquake-monitoring-automation.git
cd earthquake-monitoring-automation
python main.py
```

### Run Unit Tests

```bash
python -m unittest test_otomasyon.py -v
```

---

## Architecture Overview

```mermaid
flowchart LR
    A[CLI Input<br/>main.py] --> B[UsgsDepremIstemcisi<br/>api_istemcisi.py]
    B -->|USGS GeoJSON API| C[Model Factory<br/>modeller.py]
    C --> D[DusukRiskDeprem]
    C --> E[OrtaRiskDeprem]
    C --> F[YuksekRiskDeprem]
    D & E & F --> G[DepremRaporlayici<br/>raporlayici.py]
    G --> H[Categorized CSVs<br/>& Archived Reports]
```

> **Note:** Runtime prompts and generated report text are currently in Turkish; all module responsibilities and source identifiers remain clearly structured for straightforward localization.

---

## Author

- **Esat Mert Sayıcı** — [@Mert712](https://github.com/Mert712)
