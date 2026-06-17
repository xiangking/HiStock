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
  <a href="https://github.com/xiangking/HiStock/blob/main/LICENSE">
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

![home_page](assets/home_page.png)



## ✨ 功能特性

### 🎯 多智能体投资辩论
- **AI 董事会**: 由 AI 主持人主持的多轮辩论，多样化投资风格碰撞

- **大师人设**: 预配置巴菲特、木头姐、索罗斯、彼得·林奇等多位传奇投资者

- **上下文感知对话**: 智能体相互回应，形成动态 "智囊团"

  ![boardroom](assets/boardroom.png)

### 📊 量化因子分析智能体
- **分位数评分**: 基于市场分布的相对评分 (0-100)，客观反映个股在全市场中的位置

- **加权因子**: 可配置 PE、ROE、负债率等因子权重，支持个性化评分模型

- **多维度分析**: 价值、成长、质量三大维度，权重可自定义

- **行业归一化**: (开发中) 支持行业内相对评分，消除行业估值差异

  ![factor_analysis](assets/factor_analysis.png)

### 🔍 量化因子市场
- **实时数据**: 集成 AkShare 和 BaoStock，获取行情、估值、新闻

- **因子分析**: 技术指标 (MA, RSI, MACD) 和基本面指标 (PE/PB, ROE)

- **自定义因子**: 使用公式 DSL 创建您自己的量化因子

  ![market](assets/market.png)

### 🧩 其他专项智能体
- **新闻智能体**: 实时追踪市场动态，从海量资讯中提取关键利好利空分析

  ![news_agent](assets/news_agent.png)
  
- **研究智能体**: 深度挖掘上市公司公告与财务报告，提供详尽的基本面研究支持

  ![research_agent](assets/research_agent.png)
  
- **大师智能体**: 支持自定义人设，模拟传奇投资大师的思维方式与投资逻辑

  ![master_agent](assets/master_agent.png)

  ![yz_master_agent](assets/yz_master_agent.png)

### ⚙️ 全面的设置管理
- **模型管理**: 继承 **[ValueCell](https://github.com/ValueCell-ai/valuecell)** 的设置，支持配置 DeepSeek, OpenAI, Google 等多种模型，支持自定义 Base URL

- **智能体配置**: 可视化配置智能体参数与提示词

- **外观定制**: 红涨绿跌/绿涨红跌切换，满足不同市场习惯

- **隐私保护**: 所有密钥存储在本地，一键恢复出厂设置

  ![model_setting](assets/model_setting.png)

  ![setting](assets/setting.png)

### ⚡️ 极致用户体验
- **流式响应**: 实时辩论流，带进度指示器，让思考过程可见
- **深色模式**: 精心设计的深色/浅色主题，完美适配系统设置
- **交互优化**: 针对 A 股用户习惯优化的界面操作流程

---

## 🚀 快速开始

### 环境要求
- Python 3.12+
- [uv](https://astral.sh/uv) (推荐的包管理器)
- [Bun](https://bun.sh/)
- Rust/Cargo (Tauri 桌面构建需要)

### 安装

```bash
# 克隆仓库
git clone https://github.com/xiangking/HiStock.git
cd histock

# 安装 Python 依赖
uv sync --group dev

# 安装桌面 UI 依赖
cd frontend && bun install && cd ..
```

### 启动

```bash
# Mac / Linux
bash start.sh

# Windows (PowerShell)
.\start.ps1
```

启动脚本会构建并打开 HiStock 桌面应用。HiStock 不再作为独立网页应用启动。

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
│       ├── agents/            # AI 智能体 (Master, Quantitative, News)
│       ├── core/              # 核心框架 (Agent, Session, Message)
│       ├── services/          # 业务服务 (Factor, Scoring, Stream)
│       ├── server/            # FastAPI 应用与路由
│       ├── adapters/          # 数据适配器 (AkShare, BaoStock)
│       ├── config/            # 配置管理
│       └── utils/             # 工具函数
├── frontend/                  # 桌面 UI 渲染层 (React, 由 Tauri 打包)
│   ├── src/app/               # 应用路由与页面
│   ├── src/components/        # UI 组件库
│   └── src/lib/               # UI 工具库
└── assets/                    # 品牌资源
```

### 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | FastAPI, Agno Framework, SQLAlchemy |
| 桌面 UI | Tauri WebView, React Router 7, Vite, Tailwind CSS, shadcn/ui, Zustand |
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
