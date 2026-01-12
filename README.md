# 🚀 HiStock AI

<p align="center">
  <img src="assets/histock.png" width="200" alt="HiStock AI Logo">
</p>

<p align="center">
  <b>"Quantifying Wisdom, Democratizing Alpha."</b>
</p>

<p align="center">
  <a href="./README_zh.md">中文文档</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-features">Features</a> •
  <a href="#-architecture">Architecture</a>
</p>

<p align="center">
  <a href="https://github.com/HiStock-ai/histock/blob/main/LICENSE">
    <img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License">
  </a>
  <a href="https://python.org">
    <img src="https://img.shields.io/badge/Python-3.12%2B-green.svg" alt="Python">
  </a>
  <a href="https://react.dev">
    <img src="https://img.shields.io/badge/Frontend-React%20Router%207-61DAFB.svg" alt="Frontend">
  </a>
</p>

---

**HiStock AI** is a next-generation **Multi-Agent Investment Research & Debate Platform** tailored for the A-share market. It's your personal "AI Investment Boardroom" — simulating professional debates between legendary investors (Buffett, Munger, Soros, and more) to help you navigate market noise and uncover hidden risks and opportunities.

---

## ✨ Features

### 🎯 Multi-Agent Investment Debate
- **AI Boardroom**: Multi-round debates moderated by an AI Host with diverse investment personas
- **Master Personas**: 10+ pre-configured legendary investors with distinct strategies
- **Context-Aware Dialog**: Agents respond to each other, forming a dynamic "think tank"

### � Professional Quantitative Scoring
- **Percentile-Based Scoring**: Factors scored relative to market distribution (0-100)
- **Weighted Factors**: Configurable weights for PE, ROE, Debt Ratio, etc.
- **Multi-Dimension Analysis**: Value, Growth, Quality dimensions with customizable weights
- **Industry Normalization**: Coming soon - relative scoring within industry sectors

### 🔍 A-Share Native Intelligence
- **Real-Time Data**: Integrated with AkShare and BaoStock for quotes, valuations, and news
- **Factor Analysis**: Technical indicators (MA, RSI, MACD) and fundamental metrics (PE/PB, ROE)
- **Custom Factors**: Create your own quantitative factors using formula DSL

### 🛠️ Developer-Friendly
- **UGC Agent Engine**: Create specialized agents using natural language
- **Streaming UI**: Real-time debate streaming with progress indicators
- **REST API**: Full FastAPI backend with OpenAPI documentation

---

## 🚀 Quick Start

### Prerequisites
- Python 3.12+
- [uv](https://astral.sh/uv) (Recommended package manager)
- Node.js 18+ (for frontend)

### Installation

```bash
# Clone the repository
git clone https://github.com/HiStock-ai/histock.git
cd histock

# Install Python dependencies
uv sync --group dev

# Install frontend dependencies (optional, for development)
cd frontend && npm install && cd ..
```

### Launch

```bash
# Mac / Linux
bash start.sh

# Windows (PowerShell)
.\start.ps1
```

Access the application at **http://localhost:1420**

### Configure LLM

HiStock AI supports multiple LLM providers:
- **DeepSeek** (Recommended for cost-performance)
- **OpenAI** (GPT-4o, GPT-4)
- **Google** (Gemini)
- **Anthropic** (Claude)

1. Go to **Settings** (bottom left)
2. Add your **API Key**

---

## 🏗️ Architecture

```
histock/
├── python/                    # Backend (Python)
│   └── histock/
│       ├── agents/            # AI Agents
│       │   ├── masters/       # Investment Master Personas
│       │   ├── boardroom/     # Debate Room Logic
│       │   └── quantitative_agent/  # Factor Analysis
│       ├── services/          # Core Services
│       │   ├── factor_service.py    # Factor Evaluation Engine
│       │   └── scoring_engine.py    # Quantitative Scoring
│       ├── adapters/          # Data Adapters (AkShare, BaoStock)
│       └── server/            # FastAPI Application
├── frontend/                  # Frontend (React)
│   ├── src/app/               # Pages (Boardroom, Research, Settings)
│   └── src/components/        # UI Components
└── assets/                    # Branding Assets
```

### Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | FastAPI, Agno Framework, SQLAlchemy |
| Frontend | React Router 7, Vite, Tailwind CSS |
| Data | AkShare, BaoStock, TA-Lib |
| AI | Multi-Agent Orchestration, Streaming SSE |

---

## 🔮 Roadmap

- [ ] **Industry Normalization**: Relative scoring within industry sectors (SW/CITIC classification)
- [ ] **Backtesting Module**: Historical factor performance analysis
- [ ] **Portfolio Optimization**: Multi-stock portfolio construction
- [ ] **Mobile App**: React Native companion app

---

## 🙏 Acknowledgements

HiStock AI is proudly built upon the foundation of the **[ValueCell](https://github.com/ValueCell-ai/valuecell)** project. We extend our gratitude to the original creators for their pioneering contributions to the AI investment community.

---

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

---

## ⚠️ Disclaimer

HiStock AI is for **educational and technical research purposes only**. All insights are generated by AI models and do not constitute financial advice. Investing in the stock market involves significant risk.

---

## 📄 License

This project is licensed under the **Apache License 2.0**.

---

<div align="center">
  <p>If you find this project helpful, give us a ⭐</p>
</div>
