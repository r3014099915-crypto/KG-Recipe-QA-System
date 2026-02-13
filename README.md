# KG114 基于知识图谱的食谱智能问答系统

本项目是一个面向中文食谱场景的问答系统，核心能力是将自然语言问题转为图数据库查询，并返回可解释结果与可视化子图。

支持的交互页面：
- `P1` 首页：输入自然语言问题。
- `P2` 结果页：返回摘要与推荐列表，并提供“查看详情/查看图谱”。
- `P3` 详情页：展示食材、步骤、标签、图片。
- `P4` 图谱页：展示 Neo4j 子图（PyVis 渲染）。

## 1. 技术栈

- Python 3.11（3.9+ 也可）
- Flask + Jinja2（Web 服务与页面）
- Neo4j 5.x（知识图谱存储）
- Pydantic（结构化协议）
- PyVis（图可视化）
- SiliconFlow（OpenAI 兼容接口，用于 Step1 语义解析）

依赖见：`backend/requirements.txt`

## 2. 系统架构

后端采用四阶段流水线：

1. `Step1Parser`：将用户问题解析为结构化语义槽位（intent、菜名、口味、工艺、时长等）。
2. `Step2Planner`：根据语义槽位生成 Cypher + 参数。
3. `Step3Executor`：执行 Cypher，返回结构化结果。
4. `Step4Renderer`：渲染为前端友好的响应结构（标题、摘要、动作按钮）。

图谱页面通过 `GraphService` 从 Neo4j 拉取以菜谱为中心的子图并生成 HTML。

## 3. 目录结构（核心）

```text
KG114/
├─ backend/
│  ├─ app.py                       # Flask 入口
│  ├─ requirements.txt
│  ├─ new_KG.py                    # 导入 data/processed_recipes_graph_ready.json 到 Neo4j
│  ├─ app/
│  │  ├─ config.py                 # 环境变量配置
│  │  ├─ services.py               # 组装 LLM/Neo4j/Step1~Step4 服务
│  │  ├─ llm/client.py             # SiliconFlow 客户端
│  │  ├─ db/neo4j_client.py        # Neo4j 访问封装
│  │  ├─ nlu/                      # Step1：NLU 解析
│  │  └─ query/                    # Step2~Step4 + graph service
│  ├─ templates/                   # P1~P4 页面
│  └─ scripts/                     # 分阶段 smoke test
├─ data/
│  ├─ processed_recipes_graph_ready.json
│  ├─ processed_images/
│  └─ *_json, *_images             # 原始抓取与分类数据
└─ new_meisitianxia.py             # 爬虫（可选）
```

## 4. 环境准备与启动

### 4.1 安装依赖

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 4.2 配置环境变量（PowerShell）

```powershell
# Neo4j
$env:NEO4J_URI = "bolt://localhost:7687"
$env:NEO4J_USER = "neo4j"
$env:NEO4J_PASSWORD = "your_password"
$env:NEO4J_DB = "neo4j"

# LLM（可选）
$env:SILICONFLOW_API_KEY = "your_key"
$env:SILICONFLOW_BASE_URL = "https://api.siliconflow.cn/v1"
$env:SILICONFLOW_MODEL = "Qwen/Qwen2-7B-Instruct"
$env:SILICONFLOW_FORCE_JSON = "0"

# 无 LLM 调试模式（返回固定 Step1 JSON）
$env:DRY_RUN = "1"
```

说明：
- `DRY_RUN=1` 时可在无 API Key 场景跑通主流程。
- 未设置 `SILICONFLOW_API_KEY` 且 `DRY_RUN=0` 时，服务会报错。

### 4.3 启动后端

```powershell
cd backend
python app.py
```

访问地址：
- 首页：`http://127.0.0.1:5000/`
- 结果页：`http://127.0.0.1:5000/result?q=你的问题`
- 详情页：`http://127.0.0.1:5000/recipe/<recipe_key>/detail`
- 图谱页：`http://127.0.0.1:5000/recipe/<recipe_key>/graph`

## 5. 数据构建流程

### 5.1 从现有数据快速启动（推荐）

仓库已包含 `data/processed_recipes_graph_ready.json`，可直接导入 Neo4j。

```powershell
python backend/new_KG.py
```

说明：
- 运行脚本会提示是否清空数据库（输入 `yes` 才会执行 `DETACH DELETE`）。
- 脚本会创建约束/索引并批量导入数据。

### 5.2 从零构建（可选）

1. 使用 `new_meisitianxia.py` 采集原始菜谱与图片，写入 `data/*_json` 和 `data/*_images`。
2. 生成统一结构文件 `data/processed_recipes_graph_ready.json`（本仓库已提供结果文件）。
3. 运行 `backend/new_KG.py` 导入 Neo4j。

## 6. API 说明

- `POST /api/qa`
  - body: `{ "q": "你的问题" }`
  - 返回：`Step4Response`（可直接驱动前端）
- `GET /api/recipe/<recipe_key>/detail`
  - 返回：单菜谱详情（不走 LLM）
- `GET /api/recipe/<recipe_key>/graph?depth=2&limit=150`
  - 返回：图谱 HTML
- `GET /health`
  - 返回：服务健康状态

## 7. 构建与调试

按步骤验证：

```powershell
cd backend

# Step1: NLU 解析（建议先 DRY_RUN=1）
python scripts/step1_smoketest.py

# Step2: Cypher 规划
python scripts/step2_smoketest.py

# Step3: 执行查询（需要 Neo4j）
python scripts/step3_smoketest.py

# Step4: 最终渲染（需要 Neo4j）
python scripts/step4_smoketest.py
```

## 8. 上传 GitHub 前检查（建议）

1. 确保 Git 根目录是当前项目目录，而不是用户主目录：

```powershell
git rev-parse --show-toplevel
```

输出应为当前项目路径（`...\KG114`）。

2. 本仓库已包含 `.gitignore`，建议上传前验证忽略规则是否生效：

```powershell
git check-ignore -v backend/__pycache__/main.cpython-311.pyc
```

常用忽略项如下（以仓库内 `.gitignore` 为准）：

```gitignore
# Python
__pycache__/
*.py[cod]
*.pyo
*.pyd
.venv/
venv/

# Env / secrets
.env
.env.*

# Optional: large data (按需选择是否上传)
# data/*_images/
# data/processed_images/
```

3. 仓库体积提示：
- 当前 `data/` 目录约 **688MB**，图片文件约 **5198** 张。
- 如果要长期维护 GitHub 仓库，建议评估：
  - 仅保留 `processed_recipes_graph_ready.json`；
  - 图片改为外部存储或 Git LFS。

## 9. 常见问题

- 页面 404：确认在 `backend` 目录运行 `python app.py`。
- 查询无结果：确认 Neo4j 已导入数据，且连接参数正确。
- LLM 报错：先 `DRY_RUN=1` 验证链路，再配置 `SILICONFLOW_API_KEY`。
