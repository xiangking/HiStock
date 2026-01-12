# 🚀 HiStock AI

<p align="center">
  <img src="assets/histock.png" width="200" alt="HiStock AI Logo">
</p>

<p align="center">
  <b>"量化智慧，普惠 Alpha"</b>
</p>

<p align="center">
  <a href="./README.md">English</a> •
  <a href="#-快速开始">快速开始</a> •
  <a href="#-功能特性">功能特性</a> •
  <a href="#-技术架构">技术架构</a>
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

**HiStock AI** 是新一代 **多智能体投资研究与辩论平台**，专为 A 股市场打造。它是您的私人 "AI 投资董事会" —— 模拟巴菲特、芒格、索罗斯等传奇投资大师之间的专业辩论，帮助您穿透市场噪音，发现隐藏的风险与机会。

---

## ✨ 功能特性

### 🎯 多智能体投资辩论
- **AI 董事会**: 由 AI 主持人主持的多轮辩论，多样化投资风格碰撞
- **大师人设**: 10+ 预配置传奇投资者，包含独特的心理画像和策略
- **上下文感知对话**: 智能体相互回应，形成动态 "智囊团"

### 📊 专业量化评分
- **分位数评分**: 基于市场分布的相对评分 (0-100)
- **加权因子**: 可配置 PE、ROE、负债率等因子权重
- **多维度分析**: 价值、成长、质量三大维度，权重可自定义
- **行业归一化**: 即将支持 - 行业内相对评分

### 🔍 A股原生智能
- **实时数据**: 集成 AkShare 和 BaoStock，获取行情、估值、新闻
- **因子分析**: 技术指标 (MA, RSI, MACD) 和基本面指标 (PE/PB, ROE)
- **自定义因子**: 使用公式 DSL 创建您自己的量化因子

### 🛠️ 开发者友好
- **UGC Agent 引擎**: 使用自然语言创建专业智能体
- **流式 UI**: 实时辩论流，带进度指示器
- **REST API**: 完整的 FastAPI 后端，含 OpenAPI 文档

---

## 🚀 快速开始

### 环境要求
- Python 3.12+
- [uv](https://astral.sh/uv) (推荐的包管理器)
- Node.js 18+ (前端开发可选)

### 安装

```bash
# 克隆仓库
git clone https://github.com/HiStock-ai/histock.git
cd histock

# 安装 Python 依赖
uv sync --group dev

# 安装前端依赖（可选，用于开发）
cd frontend && npm install && cd ..
```

### 启动

```bash
# Mac / Linux
bash start.sh

# Windows (PowerShell)
.\start.ps1
```

在浏览器访问 **http://localhost:1420**

### 配置 LLM

HiStock AI 支持多种大模型提供商：
- **DeepSeek** (推荐，性价比最优)
- **OpenAI** (GPT-4o, GPT-4)
- **Google** (Gemini)
- **Anthropic** (Claude)

1. 点击左下角 **设置**
2. 添加您的 **API Key**

---

## 🏗️ 技术架构

```
histock/
├── python/                    # 后端 (Python)
│   └── histock/
│       ├── agents/            # AI 智能体
│       │   ├── masters/       # 投资大师人设
│       │   ├── boardroom/     # 辩论室逻辑
│       │   └── quantitative_agent/  # 因子分析
│       ├── services/          # 核心服务
│       │   ├── factor_service.py    # 因子评估引擎
│       │   └── scoring_engine.py    # 量化评分引擎
│       ├── adapters/          # 数据适配器 (AkShare, BaoStock)
│       └── server/            # FastAPI 应用
├── frontend/                  # 前端 (React)
│   ├── src/app/               # 页面 (辩论室、研究、设置)
│   └── src/components/        # UI 组件
└── assets/                    # 品牌资源
```

### 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | FastAPI, Agno Framework, SQLAlchemy |
| 前端 | React Router 7, Vite, Tailwind CSS |
| 数据 | AkShare, BaoStock, TA-Lib |
| AI | 多智能体编排, SSE 流式传输 |

---

## 🔮 路线图

- [ ] **行业归一化**: 行业内相对评分（申万/中信行业分类）
- [ ] **回测模块**: 历史因子表现分析
- [ ] **组合优化**: 多股票组合构建
- [ ] **移动端**: React Native 配套 App

---

## 🙏 致谢

HiStock AI 基于 **[ValueCell](https://github.com/ValueCell-ai/valuecell)** 项目构建。感谢原作者对 AI 投资社区的开创性贡献。

---

## 🤝 贡献指南

欢迎贡献！请参阅 [CONTRIBUTING.md](CONTRIBUTING.md) 了解详情。

---

## ⚠️ 免责声明

HiStock AI 仅用于 **教育和技术研究目的**。所有洞见均由 AI 模型生成，不构成投资建议。股市投资存在重大风险。

---

## 📄 开源协议

本项目采用 **Apache License 2.0** 开源协议。

---

<div align="center">
  <p>如果这个项目对您有帮助，请给我们一个 ⭐</p>
</div>
