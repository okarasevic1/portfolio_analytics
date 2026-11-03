# Portfolio Analytics & Risk Engine

A comprehensive Python and DuckDB-based quantitative finance engine designed to ingest brokers statement data, fetch historical price data with automated fallback, analyze asset correlation and risk exposure, and simulate future portfolio trajectories.

## Architecture Overview

![alt text](imgs/schema.jpg "Portfolio Project Schema")

## Key Features

1. Multi-Source Data Ingestion & Storage
   * Processes trade/position reports from CSVs or Interactive Brokers (IBKR) Web Service APIs into Parquet files.
   * Standardizes and consolidates statements into a central **DuckDB** database.

2. Resilient Price Ingestion Engine (Automated Fallback)
   * Primary Data Source: Fetches historical price data via Yahoo Finance (`yfinance`).
   * Fallback Mechanism: If price data is missing or incomplete, queries Interactive Brokers Trader Workstation (IBKR TWS) API to resolve contract details and fetch accurate historical data before storing it in DuckDB.

3. Quantitative Analytics & Risk Exposure
   * Performance & Metrics: In-depth quantitative metrics calculated using DuckDB SQL queries combined with `pandas`.
   * Correlation & Eigenvalues: Computes asset correlation matrices and analyzes eigenvalues to evaluate diversification efficiency and principal risk components.
   * Risk Exposure & MDD: Dynamic calculation of Maximum Drawdown (MDD) and portfolio risk exposure over custom time horizons.
   * Visualization: Custom reporting and plotting using `matplotlib`.

4. Predictive Simulations (In Development)
   * Monte Carlo Simulation: Parametric and historical bootstrap simulations based on historical returns profile.
   * Neural Network Time Series Generation: Machine learning-driven synthetic paths to capture non-linear market behaviors and tail-risk dynamics.

---

### Tech Stack

* **Database and Processing Engine:** DuckDB, Apache Parquet
* **Data Manipulation & Analysis:** Python 3.x, NumPy, Pandas
* **Broker APIs & Data Vendors:** `yfinance`, Interactive Brokers API (`ib_insync`, IBKR TWS)
* **Visualization:** Matplotlib
* **Machine Learning Simulations:** PyTorch

---

## Pipeline Workflow

1. Ingestion:
   Run broker import routines to read CSVs or fetch data via IBKR Web API. SQL transformations normalize input formats into uniform schema definitions.
2. Price Fetching:
   The price engine checks DuckDB for existing assets, queries external APIs, and applies fallback logic to fill gaps via IBKR TWS.
3. Analytics Engine:
   Execute analytical queries directly within DuckDB or export tabular structures to Pandas for matrix transformations (e.g., eigenvalue decomposition for diversification metrics).
4. Visualization & Simulation:
   Render drawdown curves, return series, correlation heatmaps, and run risk scenario pathways.

## Roadmap

- [x] DuckDB statement consolidation and schema setup
- [x] Primary price fetcher (Yahoo Finance integration)
- [x] IBKR TWS API fallback pipeline for missing contracts/prices
- [x] Quantitative metrics computation & Matplotlib visualization engine
- [x] Asset correlation & Eigenvalue diversification analysis
- [ ] Monte Carlo Simulation engine implementation
- [ ] Neural Network time-series generation model deployment


### Results: