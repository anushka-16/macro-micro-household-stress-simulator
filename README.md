Project Overview

Household financial stability plays a critical role in overall economic resilience. Rising inflation, volatile asset markets, uncertain income streams, and increasing debt burdens expose households to significant financial stress. However, traditional financial models often fail to connect macroeconomic shocks with micro-level household outcomes in a unified framework.

This project develops a Macro–Micro Household Stress Testing Simulator tailored for the Indian context, integrating macroeconomic indicators with household-level financial data to simulate financial trajectories under multiple stress scenarios. The system evaluates household resilience by tracking income, expenses, EMIs, savings, assets, liquidity runway, net worth dynamics, and default risk over time.

Objectives

Link macroeconomic shocks (inflation, interest rates, equity market movements) to household-level financial outcomes

Simulate household financial behavior under baseline, mild-stress, severe-stress, and custom scenarios

Quantify financial vulnerability, liquidity stress, and default risk

Provide a modular, extensible pipeline suitable for policy analysis, research, and fintech applications

Key Features

Scenario-based stress testing using macroeconomic inputs

Monte Carlo simulations for household financial paths

Dynamic tracking of:

  Income & expenses

  EMI burden & burden ratios

  Savings and asset valuation

  Liquidity runway

  Net worth drawdowns

Risk flags for high burden, low liquidity, and default risk

Flask-based web interface for user input and result visualization

Modular multi-phase pipeline (Phase 1–6)

System Architecture

| Phase     | Description                                 |
| --------- | ------------------------------------------- |
| Phase 1   | Data ingestion & standardization            |
| Phase 2   | Household feature engineering               |
| Phase 2.5 | Snapshot generation & validation            |
| Phase 3   | Macroeconomic scenario design               |
| Phase 4   | Monte Carlo simulation of household paths   |
| Phase 5   | KPI computation & risk flagging             |
| Phase 6   | Validation, stress comparison & backtesting |


Project Structure

├── configs/                # Scenario and model configurations (YAML)
├── server/                 # Flask backend and routing
├── stress_sim/             # Core stress simulation logic
├── templates/              # HTML templates
├── static/                 # CSS and static assets
├── run_phase2_build_features.py
├── run_phase2p5.py
├── run_phase3.py
├── monte_carlo.py          # Phase 4 Monte Carlo engine
├── phase5_kpis.py          # KPI computation logic
├── testing/                # Validation and testing scripts
├── block diagram/          # System architecture diagrams
├── SRS/                    # Software Requirement Specification
├── README.md
└── .gitignore

Data & Outputs Disclaimer

To maintain data privacy, repository cleanliness, and reproducibility, the following are intentionally excluded from this repository:

Raw datasets (partA/, partB/)

Generated outputs (data_interim/, outputs/)

Database files and environment secrets

The repository focuses on code, logic, and system design.

Tech Stack

Programming Language: Python

Libraries: Pandas, NumPy, PyYAML

Backend: Flask

Modeling: Monte Carlo Simulation

Data Handling: Modular CSV pipelines

Visualization: HTML/CSS dashboards

