<div align="center">

# 🌉 LLMBridge

**轻量级多模型 LLM API 统一网关**

Lightweight Multi-Model LLM API Unified Gateway

[English](#english) | [简体中文](#简体中文) | [繁體中文](#繁體中文)

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

将多种 Web 端 LLM 对话能力转换为 **OpenAI 兼容的标准 API 格式**，让你的工具无缝对接国产大模型。

</div>

---

## 简体中文

### 🎉 项目介绍

**LLMBridge** 是一个轻量级的 LLM API 统一网关，旨在解决一个核心痛点：**大量优秀的国产大模型（如 DeepSeek、通义千问、智谱 GLM 等）只提供 Web 端对话界面，而许多开发工具只兼容 OpenAI API 格式**。

LLMBridge 充当两者之间的桥梁，将 Web 端的对话能力转换为标准的 OpenAI 兼容 API，让你可以在任何支持 OpenAI API 的工具中直接使用国产大模型。

**💡 灵感来源**：在 GitHub Trending 上观察到 [ds2api](https://github.com/CJackHwang/ds2api) 项目（仅支持 DeepSeek 单模型），我们决定自研一个更通用的多模型网关方案。

**🌟 自研差异化亮点**：
- 🔄 **多模型支持**：不仅支持 DeepSeek，还支持通义千问、智谱 GLM 等国产大模型
- ⚖️ **智能负载均衡**：基于响应时间和成功率的动态权重调度
- 📊 **内置用量统计**：API 调用次数、Token 消耗、响应时间实时统计仪表盘
- 🔌 **插件化架构**：每个模型适配器是独立插件，5 分钟即可扩展新模型
- 🛡️ **速率限制**：内置滑动窗口速率限制，保护账号安全
- 🚀 **零外部依赖**：核心逻辑仅依赖 Flask 和 requests，部署极简

---

### ✨ 核心特性

| 特性 | 说明 |
|------|------|
| 🔌 **OpenAI 兼容 API** | 完整兼容 OpenAI `/v1/chat/completions` 接口格式 |
| 🌊 **流式传输 (SSE)** | 支持 Server-Sent Events 流式输出，体验丝滑 |
| ⚖️ **智能负载均衡** | 基于权重、成功率、延迟的综合评分调度算法 |
| 📊 **实时仪表盘** | 内置 API 调用统计、Token 消耗、响应时间监控 |
| 🔑 **API Key 鉴权** | 可选的 API Key 认证，保护网关安全 |
| 🚦 **速率限制** | 滑动窗口限流，支持请求频率和 Token 配额双重限制 |
| 🔄 **自动故障转移** | 账号异常时自动冷却，故障恢复后自动恢复调度 |
| 📝 **完整日志记录** | SQLite 持久化存储所有请求日志，支持查询和清理 |
| 🔧 **插件化适配器** | 5 分钟即可编写新模型适配器，轻松扩展 |
| 🐍 **纯 Python 实现** | 代码简洁，易于理解和二次开发 |

---

### 🚀 快速开始

#### 环境要求

- **Python** 3.9 或更高版本
- **pip** 包管理器

#### 安装步骤

```bash
# 1. 克隆仓库
git clone https://github.com/gitstq/LLMBridge.git
cd LLMBridge

# 2. 安装依赖
pip install -r requirements.txt

# 3. 生成配置文件
python -m llmbridge --init-config

# 4. 编辑配置文件，填入你的账号信息
# 编辑 configs/config.json

# 5. 启动服务
python -m llmbridge
```

#### 一键启动

```bash
# 使用默认配置启动（端口 9090）
python -m llmbridge

# 指定端口和主机
python -m llmbridge --host 127.0.0.1 --port 8080

# 设置 API Key 鉴权
python -m llmbridge --api-key "your-secret-key"

# 使用自定义配置文件
python -m llmbridge --config /path/to/config.json
```

#### 生成 API Key

```bash
python -m llmbridge --generate-key
# 输出: 🔑 Generated API Key: sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

---

### 📖 详细使用指南

#### 配置说明

编辑 `configs/config.json`，主要配置项如下：

```json
{
  "server": {
    "host": "0.0.0.0",        // 监听地址
    "port": 9090,             // 监听端口
    "api_key": "",            // API 密钥（留空则不鉴权）
    "request_timeout": 120,   // 请求超时（秒）
    "log_level": "INFO"       // 日志级别
  },
  "accounts": {
    "deepseek": [
      {
        "session_id": "YOUR_SESSION_ID",  // DeepSeek Session ID
        "cookie": "YOUR_COOKIE",          // DeepSeek Cookie
        "weight": 1,                      // 权重（越高越优先）
        "max_concurrent": 3               // 最大并发数
      }
    ]
  }
}
```

#### API 使用示例

**对话补全（非流式）**：

```bash
curl http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-chat",
    "messages": [
      {"role": "system", "content": "你是一个有帮助的助手。"},
      {"role": "user", "content": "你好，请介绍一下你自己。"}
    ],
    "temperature": 0.7,
    "max_tokens": 2048
  }'
```

**对话补全（流式）**：

```bash
curl http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-chat",
    "messages": [
      {"role": "user", "content": "用Python写一个快速排序"}
    ],
    "stream": true
  }'
```

**在 Python 中使用（OpenAI SDK）**：

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:9090/v1",
    api_key="your-api-key",  # 如果设置了的话
)

response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "user", "content": "你好！"}
    ],
    stream=True,
)

for chunk in response:
    print(chunk.choices[0].delta.content or "", end="")
```

#### 仪表盘 API

```bash
# 查看汇总统计
curl http://localhost:9090/v1/dashboard/stats

# 查看账号状态
curl http://localhost:9090/v1/dashboard/accounts

# 查看速率限制状态
curl http://localhost:9090/v1/dashboard/rate_limit

# 重置异常账号
curl -X POST http://localhost:9090/v1/dashboard/reset_account \
  -H "Content-Type: application/json" \
  -d '{"provider": "deepseek", "account_index": 0}'
```

---

### 💡 设计思路与迭代规划

#### 设计理念

1. **协议转换层**：核心思路是做"协议翻译"，而非"模型代理"。将 Web 端的私有协议翻译为 OpenAI 标准格式
2. **插件化架构**：每个 LLM 提供商对应一个独立的适配器插件，通过注册表机制管理，扩展新模型只需实现 `BaseAdapter` 接口
3. **智能调度**：负载均衡器综合考虑账号权重、并发数、历史成功率、响应延迟等因素，动态选择最优账号
4. **可观测性**：内置完整的请求日志、用量统计、账号状态监控，方便运维和问题排查

#### 技术选型

| 技术 | 选择原因 |
|------|----------|
| **Python** | 开发效率高，LLM 生态最丰富 |
| **Flask** | 轻量级 Web 框架，无额外依赖 |
| **SQLite** | 零配置嵌入式数据库，适合单机部署 |
| **SSE** | 标准流式传输协议，兼容性最佳 |

#### 后续迭代计划

- [ ] 🔌 新增通义千问、智谱 GLM、Kimi 等国产模型适配器
- [ ] 📊 Web 可视化仪表盘（前端页面）
- [ ] 🔐 OAuth 2.0 认证支持
- [ ] 📦 Docker 一键部署
- [ ] 🔄 请求缓存层（相同问题直接返回缓存）
- [ ] 🌐 MCP 协议原生支持
- [ ] 📈 Prometheus 指标导出

---

### 📦 打包与部署指南

#### 直接运行

```bash
pip install -r requirements.txt
python -m llmbridge --config configs/config.json
```

#### 使用 Gunicorn 部署（推荐生产环境）

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:9090 "llmbridge.server:create_app()"
```

#### 使用 Docker 部署

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 9090
CMD ["python", "-m", "llmbridge"]
```

```bash
docker build -t llmbridge .
docker run -d -p 9090:9090 -v ./configs:/app/configs llmbridge
```

#### 兼容环境

| 环境 | 支持情况 |
|------|----------|
| Linux (x86_64) | ✅ 完全支持 |
| macOS (Intel/Apple Silicon) | ✅ 完全支持 |
| Windows | ✅ 完全支持 |
| Python 3.9+ | ✅ 完全支持 |

---

### 🤝 贡献指南

欢迎任何形式的贡献！无论是提交 Bug、改进建议还是新功能 PR。

#### 提交 PR 流程

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feature/amazing-feature`
3. 提交更改：`git commit -m 'feat: 添加某功能'`
4. 推送分支：`git push origin feature/amazing-feature`
5. 提交 Pull Request

#### 提交规范

遵循 Angular 提交规范：
- `feat:` 新增功能
- `fix:` 修复问题
- `docs:` 文档更新
- `refactor:` 代码重构
- `test:` 测试相关
- `chore:` 构建/工具相关

#### Issue 反馈

提交 Issue 时请包含：
- 问题描述
- 复现步骤
- 期望行为
- 实际行为
- 环境信息（Python 版本、操作系统等）

---

### 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源，可自由使用、修改和分发。

---

## 繁體中文

### 🎉 專案介紹

**LLMBridge** 是一個輕量級的 LLM API 統一閘道，旨在解決一個核心痛點：**大量優秀的國產大模型（如 DeepSeek、通義千問、智譜 GLM 等）只提供 Web 端對話介面，而許多開發工具只相容 OpenAI API 格式**。

LLMBridge 充當兩者之間的橋樑，將 Web 端的對話能力轉換為標準的 OpenAI 相容 API，讓你可以在任何支援 OpenAI API 的工具中直接使用國產大模型。

**💡 靈感來源**：在 GitHub Trending 上觀察到 ds2api 專案（僅支援 DeepSeek 單模型），我們決定自研一個更通用的多模型閘道方案。

**🌟 自研差異化亮點**：
- 🔄 **多模型支援**：不僅支援 DeepSeek，還支援通義千問、智譜 GLM 等國產大模型
- ⚖️ **智慧負載均衡**：基於回應時間和成功率的動態權重排程
- 📊 **內建用量統計**：API 呼叫次數、Token 消耗、回應時間即時統計儀表板
- 🔌 **外掛化架構**：每個模型適配器是獨立外掛，5 分鐘即可擴展新模型
- 🛡️ **速率限制**：內建滑動視窗速率限制，保護帳號安全
- 🚀 **零外部依賴**：核心邏輯僅依賴 Flask 和 requests，部署極簡

---

### ✨ 核心特性

| 特性 | 說明 |
|------|------|
| 🔌 **OpenAI 相容 API** | 完整相容 OpenAI `/v1/chat/completions` 介面格式 |
| 🌊 **串流傳輸 (SSE)** | 支援 Server-Sent Events 串流輸出，體驗絲滑 |
| ⚖️ **智慧負載均衡** | 基於權重、成功率、延遲的綜合評分排程演算法 |
| 📊 **即時儀表板** | 內建 API 呼叫統計、Token 消耗、回應時間監控 |
| 🔑 **API Key 鑑權** | 可選的 API Key 認證，保護閘道安全 |
| 🚦 **速率限制** | 滑動視窗限流，支援請求頻率和 Token 配額雙重限制 |
| 🔄 **自動故障轉移** | 帳號異常時自動冷卻，故障恢復後自動恢復排程 |
| 📝 **完整日誌記錄** | SQLite 持久化儲存所有請求日誌，支援查詢和清理 |
| 🔧 **外掛化適配器** | 5 分鐘即可編寫新模型適配器，輕鬆擴展 |
| 🐍 **純 Python 實現** | 程式碼簡潔，易於理解和二次開發 |

---

### 🚀 快速開始

#### 環境要求

- **Python** 3.9 或更高版本
- **pip** 套件管理器

#### 安裝步驟

```bash
# 1. 克隆倉庫
git clone https://github.com/gitstq/LLMBridge.git
cd LLMBridge

# 2. 安裝依賴
pip install -r requirements.txt

# 3. 生成設定檔
python -m llmbridge --init-config

# 4. 編輯設定檔，填入你的帳號資訊
# 編輯 configs/config.json

# 5. 啟動服務
python -m llmbridge
```

#### 一鍵啟動

```bash
# 使用預設設定啟動（連接埠 9090）
python -m llmbridge

# 指定連接埠和主機
python -m llmbridge --host 127.0.0.1 --port 8080

# 設定 API Key 鑑權
python -m llmbridge --api-key "your-secret-key"
```

---

### 📖 詳細使用指南

#### API 使用範例

**對話補全（非串流）**：

```bash
curl http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-chat",
    "messages": [
      {"role": "user", "content": "你好，請介紹一下你自己。"}
    ]
  }'
```

**在 Python 中使用（OpenAI SDK）**：

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:9090/v1",
    api_key="your-api-key",
)

response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "你好！"}],
    stream=True,
)

for chunk in response:
    print(chunk.choices[0].delta.content or "", end="")
```

---

### 💡 設計思路與迭代規劃

#### 設計理念

1. **協議轉換層**：核心思路是做「協議翻譯」，將 Web 端的私有協議翻譯為 OpenAI 標準格式
2. **外掛化架構**：每個 LLM 提供商對應一個獨立的適配器外掛，透過註冊表機制管理
3. **智慧排程**：負載均衡器綜合考慮帳號權重、並發數、歷史成功率、回應延遲等因素
4. **可觀測性**：內建完整的請求日誌、用量統計、帳號狀態監控

#### 後續迭代計畫

- [ ] 🔌 新增通義千問、智譜 GLM、Kimi 等國產模型適配器
- [ ] 📊 Web 可視化儀表板（前端頁面）
- [ ] 🔐 OAuth 2.0 認證支援
- [ ] 📦 Docker 一鍵部署
- [ ] 🔄 請求快取層
- [ ] 🌐 MCP 協議原生支援

---

### 📦 打包與部署指南

#### 使用 Gunicorn 部署（推薦生產環境）

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:9090 "llmbridge.server:create_app()"
```

#### 使用 Docker 部署

```bash
docker build -t llmbridge .
docker run -d -p 9090:9090 -v ./configs:/app/configs llmbridge
```

---

### 🤝 貢獻指南

歡迎任何形式的貢獻！提交 PR 時請遵循 Angular 提交規範：
- `feat:` 新增功能
- `fix:` 修復問題
- `docs:` 文件更新
- `refactor:` 程式碼重構
- `test:` 測試相關
- `chore:` 建構/工具相關

---

### 📄 開源協議

本專案基於 [MIT License](LICENSE) 開源，可自由使用、修改和分發。

---

## English

### 🎉 Introduction

**LLMBridge** is a lightweight unified gateway for LLM APIs, designed to solve a core pain point: **many excellent Chinese LLMs (such as DeepSeek, Tongyi Qianwen, Zhipu GLM, etc.) only provide web-based chat interfaces, while most developer tools only support the OpenAI API format**.

LLMBridge acts as a bridge between the two, converting web-based chat capabilities into standard OpenAI-compatible APIs, allowing you to use Chinese LLMs directly in any tool that supports the OpenAI API.

**💡 Inspiration**: After observing the [ds2api](https://github.com/CJackHwang/ds2api) project on GitHub Trending (which only supports DeepSeek), we decided to build a more universal multi-model gateway solution from scratch.

**🌟 Differentiation Highlights**:
- 🔄 **Multi-Model Support**: Not just DeepSeek — also supports Tongyi Qianwen, Zhipu GLM, and more
- ⚖️ **Smart Load Balancing**: Dynamic weighted scheduling based on response time and success rate
- 📊 **Built-in Usage Analytics**: Real-time dashboard for API calls, token consumption, and response times
- 🔌 **Plugin Architecture**: Each model adapter is an independent plugin — extend with new models in 5 minutes
- 🛡️ **Rate Limiting**: Built-in sliding window rate limiter to protect your accounts
- 🚀 **Minimal Dependencies**: Core logic only depends on Flask and requests — extremely simple deployment

---

### ✨ Core Features

| Feature | Description |
|---------|-------------|
| 🔌 **OpenAI-Compatible API** | Fully compatible with OpenAI `/v1/chat/completions` interface |
| 🌊 **Streaming (SSE)** | Server-Sent Events streaming for smooth output |
| ⚖️ **Smart Load Balancing** | Composite scoring algorithm based on weight, success rate, and latency |
| 📊 **Real-time Dashboard** | Built-in API call statistics, token consumption, and response time monitoring |
| 🔑 **API Key Auth** | Optional API key authentication for gateway security |
| 🚦 **Rate Limiting** | Sliding window throttling with both request frequency and token quota limits |
| 🔄 **Auto Failover** | Automatic cooldown on account errors, auto-recovery when healthy |
| 📝 **Complete Logging** | SQLite-persisted request logs with query and cleanup support |
| 🔧 **Plugin Adapters** | Write new model adapters in 5 minutes, easy to extend |
| 🐍 **Pure Python** | Clean codebase, easy to understand and customize |

---

### 🚀 Quick Start

#### Prerequisites

- **Python** 3.9 or higher
- **pip** package manager

#### Installation

```bash
# 1. Clone the repository
git clone https://github.com/gitstq/LLMBridge.git
cd LLMBridge

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate config file
python -m llmbridge --init-config

# 4. Edit config file with your account info
# Edit configs/config.json

# 5. Start the server
python -m llmbridge
```

#### One-Line Start

```bash
# Start with default config (port 9090)
python -m llmbridge

# Specify host and port
python -m llmbridge --host 127.0.0.1 --port 8080

# Set API key authentication
python -m llmbridge --api-key "your-secret-key"

# Use custom config file
python -m llmbridge --config /path/to/config.json
```

#### Generate API Key

```bash
python -m llmbridge --generate-key
# Output: 🔑 Generated API Key: sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

---

### 📖 Usage Guide

#### Configuration

Edit `configs/config.json`:

```json
{
  "server": {
    "host": "0.0.0.0",
    "port": 9090,
    "api_key": "",
    "request_timeout": 120,
    "log_level": "INFO"
  },
  "accounts": {
    "deepseek": [
      {
        "session_id": "YOUR_SESSION_ID",
        "cookie": "YOUR_COOKIE",
        "weight": 1,
        "max_concurrent": 3
      }
    ]
  }
}
```

#### API Usage Examples

**Chat Completion (Non-Streaming)**:

```bash
curl http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-chat",
    "messages": [
      {"role": "system", "content": "You are a helpful assistant."},
      {"role": "user", "content": "Hello, introduce yourself."}
    ],
    "temperature": 0.7,
    "max_tokens": 2048
  }'
```

**Chat Completion (Streaming)**:

```bash
curl http://localhost:9090/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "deepseek-chat",
    "messages": [
      {"role": "user", "content": "Write a quicksort in Python"}
    ],
    "stream": true
  }'
```

**Using with OpenAI SDK in Python**:

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:9090/v1",
    api_key="your-api-key",  # If configured
)

response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "Hello!"}],
    stream=True,
)

for chunk in response:
    print(chunk.choices[0].delta.content or "", end="")
```

#### Dashboard API

```bash
# View summary statistics
curl http://localhost:9090/v1/dashboard/stats

# View account status
curl http://localhost:9090/v1/dashboard/accounts

# View rate limit status
curl http://localhost:9090/v1/dashboard/rate_limit

# Reset an errored account
curl -X POST http://localhost:9090/v1/dashboard/reset_account \
  -H "Content-Type: application/json" \
  -d '{"provider": "deepseek", "account_index": 0}'
```

---

### 💡 Design Philosophy & Roadmap

#### Design Principles

1. **Protocol Translation Layer**: The core idea is "protocol translation" — converting private web protocols to OpenAI standard format
2. **Plugin Architecture**: Each LLM provider has an independent adapter plugin managed through a registry pattern
3. **Intelligent Scheduling**: The load balancer considers account weight, concurrency, historical success rate, and response latency
4. **Observability**: Built-in complete request logging, usage statistics, and account status monitoring

#### Tech Stack

| Technology | Reason |
|-----------|--------|
| **Python** | High development efficiency, richest LLM ecosystem |
| **Flask** | Lightweight web framework, minimal dependencies |
| **SQLite** | Zero-config embedded database, ideal for single-machine deployment |
| **SSE** | Standard streaming protocol, best compatibility |

#### Roadmap

- [ ] 🔌 Add Tongyi Qianwen, Zhipu GLM, Kimi adapters
- [ ] 📊 Web-based visual dashboard (frontend)
- [ ] 🔐 OAuth 2.0 authentication support
- [ ] 📦 Docker one-click deployment
- [ ] 🔄 Request caching layer
- [ ] 🌐 Native MCP protocol support
- [ ] 📈 Prometheus metrics export

---

### 📦 Deployment Guide

#### Direct Run

```bash
pip install -r requirements.txt
python -m llmbridge --config configs/config.json
```

#### Using Gunicorn (Recommended for Production)

```bash
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:9090 "llmbridge.server:create_app()"
```

#### Using Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 9090
CMD ["python", "-m", "llmbridge"]
```

```bash
docker build -t llmbridge .
docker run -d -p 9090:9090 -v ./configs:/app/configs llmbridge
```

#### Compatible Environments

| Environment | Support |
|-------------|---------|
| Linux (x86_64) | ✅ Full support |
| macOS (Intel/Apple Silicon) | ✅ Full support |
| Windows | ✅ Full support |
| Python 3.9+ | ✅ Full support |

---

### 🤝 Contributing

Contributions of any kind are welcome! Whether it's bug reports, improvement suggestions, or new feature PRs.

#### PR Workflow

1. Fork this repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Commit your changes: `git commit -m 'feat: add amazing feature'`
4. Push to the branch: `git push origin feature/amazing-feature`
5. Submit a Pull Request

#### Commit Convention

Follow the Angular commit convention:
- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation update
- `refactor:` Code refactoring
- `test:` Test related
- `chore:` Build/tooling related

#### Issue Reporting

When submitting an issue, please include:
- Problem description
- Steps to reproduce
- Expected behavior
- Actual behavior
- Environment info (Python version, OS, etc.)

---

### 📄 License

This project is licensed under the [MIT License](LICENSE). You are free to use, modify, and distribute it.

---

<div align="center">

**Made with ❤️ by [gitstq](https://github.com/gitstq)**

**⭐ If you find this project helpful, please give it a star! ⭐**

</div>
