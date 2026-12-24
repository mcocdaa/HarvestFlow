---
title: 项目定位
description: HarvestFlow 差异化能力、目标场景与边界
version: "2.0"
---

# 项目定位

> Status: active | Authority: mixed (Part I user-approved; Part II ai-derived)

HarvestFlow 是**本地优先**的 AI Agent 会话数据流水线：把散落在文件中的 Agent 会话变成可评分、可复核、可追溯、可直接用于微调的 SFT/DPO 数据集。

## Part I: User Design

*持久用户锚点（`Authority: user-approved`）。变更须先说明权衡并获得确认。*

### 一句话定位

> 跑在自己机器上的「采集 → 可解释自动评分 → 人工复核 → SFT/DPO 导出」闭环，与 OpenClaw 双向打通，状态机严格守恒、操作全留痕。

### 目标场景

| 场景 | 说明 |
| :--- | :--- |
| 个人开发者 / 小团队 | 把日常与 Agent 的高价值轨迹沉淀为 ShareGPT / Alpaca / OpenAI Messages / DPO 训练数据 |
| OpenClaw 用户 | 批量解析 OpenClaw v3 导出，按工具调用、多步决策链与明确输出质量筛选会话 |
| 数据合规敏感场景 | 数据不出本机：FastAPI + SQLite + 自动 PII 脱敏 + 可选 Bearer 鉴权，零外部云依赖 |

### 非目标（Non-goals）

- 不做云端多租户 SaaS 与账号计费体系
- 不做众包任务分发平台
- 不做模型训练与在线推理服务
- 不在核心层硬编码第三方数据源 SDK（一律通过类型化插件扩展）

## Part II: AI-Derived Implementation

*可替换派生实现（`Authority: ai-derived`），服务于 Part I 的定位与边界。*

### 核心能力与代码入口

| 能力 | 说明 | 代码入口 |
| :--- | :--- | :--- |
| 显式容器与配置校验 | `pydantic-settings` + `AppContainer` + FastAPI `app.state` 依赖注入 | `backend/core/settings.py`, `backend/core/container.py` |
| 本地优先与读写分离 | SQLite WAL 1 写 + 4–8 读连接池 + Keyset 游标分页 | `backend/core/database_manager.py`, `backend/core/db.py` |
| 状态机与原子审计 | `raw → curated → approved/rejected`，审批统一经 `apply_review` 原子落库 | `backend/managers/session_manager.py` |
| 可解释评分与脱敏 | `1–5` 分制（默认自动通过阈值 `5`），内置规则评分、OpenClaw 评分器与 PII 清洗器 | `backend/managers/curator_manager.py`, `plugins/curators/` |
| 类型化插件协议 | `SessionCollector` / `SessionScorer` / `SessionSanitizer` / `ReviewExtension` / `BaseSecretsClient` | `backend/core/protocols.py`, `plugins/` |
| 多格式导出与打包 | 支持 `ShareGPT`、`Alpaca`、`OpenAI Messages`、`DPO` JSONL 导出与 ZIP 批量下载 | `backend/managers/exporter_manager.py` |
| OpenClaw 双向集成 | 后端解析 OpenClaw v3 JSONL；OpenClaw 扩展子模块提供 `harvestflow_*` 工具 | `plugins/collectors/openclaw/`, `plugins/plugin-openclaw-to-harvestflow/` |
