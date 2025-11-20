# 📘 Information Asymmetry Measure (IAM) Project

## 🧭 Overview

The **Information Asymmetry Measure (IAM)** project aims to build a comprehensive, multi-level factor that captures how information flows in financial markets. IAM is constructed in two layers:

1. **IAM-Lite** — built using daily OHLCV and fundamentals (from SIF data)
2. **IAM-Pro** — built using microstructure features from WRDS TAQ (trades & quotes)

The final deliverable is a unified IAM factor integrated with the SIF alpha engine for backtesting and research use.

---

## 🎯 Project Goals

### **1. Build IAM-Lite (Daily Data)**

Compute a daily and monthly information-asymmetry factor using:

- Amihud illiquidity  
- High–low spread proxy  
- Dollar volume / turnover  
- Return volatility  

IAM-Lite uses only **Sharadar/SIF daily data** and works entirely within the existing SIF infrastructure.

---

### **2. Build IAM-Pro (Microstructure Data)**

Using WRDS TAQ intraday data, compute microstructure-level features:

- Kyle’s Lambda  
- Effective and realized bid–ask spread  
- Order imbalance  
- Signed order flow  
- Microstructure volatility  
- Depth, imbalance, and trade-to-trade metrics  

IAM-Pro represents true microstructure information asymmetry.

---

### **3. Integrate & Backtest IAM**

Once both layers are ready, combine them into a unified IAM factor and evaluate it using the SIF backtest framework:

- Construct long–short portfolios  
- Compute IC, IR, and t-stats  
- Run bucket tests  
- Perform factor regressions (e.g., Fama–MacBeth)  
- Produce a full research report  

---

## 👥 Team Structure (3 Teams)

### **Team 1 — Microstructure / WRDS TAQ (IAM-Pro)**

**Goal:** Build IAM-Pro using WRDS TAQ trades & quotes.

**Responsibilities:**

- WRDS TAQ data extraction and cleaning  
- Compute:  
  - Kyle’s Lambda  
  - Effective / realized spreads  
  - Order imbalance  
  - Signed order flow  
  - Microstructure illiquidity  
  - Quote-based and trade-based volatility  
- Deliver `IAM_Pro_Microstructure.parquet`  

---

### **Team 2 — IAM-Lite (Daily SIF Data)**

**Goal:** Build IAM-Lite using daily OHLCV and fundamentals.

**Responsibilities:**

- Implement IAM-Lite components (Amihud, HL-spread, turnover, volatility)  
- Cross-sectional z-scoring  
- Monthly aggregation  
- Produce IAM-Lite factor panel  
- Run initial backtests using SIF backtesters  

**Deliverable:**  
`IAM_Lite.parquet`

---

### **Team 3 — Integration & Backtesting Team**

**Goal:** Combine IAM-Lite + IAM-Pro and run full alpha research.

**Responsibilities:**

- Merge daily and microstructure panels  
- Handle missing data, normalization, and alignment  
- Build unified IAM  
- Run portfolio-level backtests  
- Bucket tests  
- Factor regressions  
- Generate research report  

**Deliverables:**  
- `IAM_Final.parquet`  
- `IAM_Backtest_Report.pdf`

---

## 📂 Repository Structure

information_asymmetry_measure/
│
├── data.py # Daily SIF data loader (IAM-Lite)
├── components.py # IAM-Lite feature calculations
├── pipeline.py # IAM-Lite monthly factor builder
├── microstructure/ # (Team 1) WRDS TAQ processing + IAM-Pro features
├── integration/ # (Team 3) Merge IAM-Lite + IAM-Pro
├── backtests/ # (Team 3) IAM alpha backtesting
├── plots/ # Visualizations
├── debug_iam_data.py # Quick test script for SIF data access
└── README.md # This file

yaml
Copy code

---

## 🏁 Final Deliverables

- `IAM_Lite.parquet` — Daily/monthly IAM-Lite factor  
- `IAM_Pro_Microstructure.parquet` — Intraday microstructure panel  
- `IAM_Final.parquet` — Unified IAM factor  
- `IAM_Backtest_Report.pdf` — Full backtest & research report  
- Clean, modular code suitable for future SIF quant teams  

---

## 🚀 Next Steps

- Implement IAM-Lite core components and pipeline  
- Build WRDS TAQ microstructure ingestion pipeline  
- Develop unified IAM integration  
- Run SIF backtests and produce factor analytics  

