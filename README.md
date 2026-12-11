# 医学科学数字化平台(DEMO)

面向医学部的研究工作台，覆盖医学与临床监察、医学撰写、竞品调研和知识库。项目处于内部研发阶段。当前主流程是导入电子数据采集系统（EDC）的数据、审阅不良事件和严重不良事件（AE/SAE）及检验待办、跟进医学质疑，并用固定批次复算安全性结果。

## 工作入口

实际菜单及数据范围由角色和研究或笔记本的授权决定。

| 入口 | 路径 | 当前用途 |
| --- | --- | --- |
| 工作台 | `/dashboard` | 查看授权研究的 AE/SAE 待审和未关闭 Query |
| 医学与临床监察 | `/studies` | EDC 导入预览、批次差异审阅、个例、检验证据、Query、访视复核与安全性汇总 |
| 医学撰写 | `/writing` | 方案、CSR 与 eCTD 部分模块草稿，TFL 核查、版本与复核 |
| 竞品调研 | `/competitor` | 药物与试验资料、ClinicalTrials.gov 快照、结果提取和描述性对照 |
| 知识库 | `/notebooks` | 资料管理、检索、证据问答和协作 |
| AI 任务 | `/agents` | 知识问答、竞品采集、监察候选和 CSR 草稿，另提供研究规则审批 |
| 药物警戒、法规申报、语义治理 | `/safety`、`/regulatory`、`/governance` | 个例安全性报告、申报资料工作台、临床数据字典与治理入口 |

医学监察试点从「数据导入」开始。先核对源表映射与给药覆盖，再在「AE/SAE 清单」或「待办与 Query」审阅本批发现。访视超窗使用已批准的研究规则，研究团队可在「临床监察」复核候选并比对外部偏离清单。正式对中心发送 Query 走研究的 EDC 流程。

## 本地运行

推荐 Python 3.12、Node.js 22.12+ 和 MySQL 8。知识库检索需要 Elasticsearch 8.x，语义召回另需 Embedding 配置。前端使用 React、TypeScript、Vite 和 Ant Design，API 使用 FastAPI 和 SQLAlchemy。

### 后端

先启动 MySQL，并为本地开发准备一个空库和有权限的账号。需要检索功能时同时启动 Elasticsearch。执行以下命令后，在 `backend/.env` 填写数据库连接、`SECRET_KEY` 及所用服务的配置。开发环境通过显式命令管理数据库时，将 `DB_AUTO_MIGRATE` 设为 `false`。

```bash
cd backend
python3.12 -m venv ~/.venvs/medical-science
source ~/.venvs/medical-science/bin/activate
python -m pip install -r requirements-runtime.lock
test -f .env || cp .env.example .env
```

全新空库按当前 ORM 模型建表，随后把 Alembic 基线标到当前迁移头。已经由 Alembic 管理的开发库直接执行 `alembic upgrade head`。

```bash
python scripts/bootstrap_database.py --empty-database && alembic stamp head
```

要体验合成研究和演示账号，在本地演示库执行 `python seed_data.py`。账号配置见 [演示种子脚本](backend/seed_data.py)。

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

[API 文档](http://127.0.0.1:8000/docs) · [健康检查](http://127.0.0.1:8000/health)

### 前端

在另一终端从仓库根目录执行以下命令。Vite 将 `/api` 代理到本地 8000 端口。

```bash
cd frontend
npm ci --ignore-scripts
npm run dev
```

[打开本地工作台](http://localhost:5173)

### 后台任务

使用 AI 任务时，在 `backend/` 单独启动 Worker。启用周期任务时，再开启一个终端运行 Scheduler。每个后端终端先激活同一虚拟环境，两个进程使用与 API 相同的数据库和 `UPLOAD_DIR`。知识问答与 CSR 草稿所需的模型设置见 [环境变量示例](backend/.env.example)。

```bash
python -m app.agent_worker
```

```bash
python -m app.agent_worker --scheduler
```

## 验证与试点

在已激活虚拟环境的 `backend/` 运行后端回归。

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q
```

在 `frontend/` 运行前端测试和生产构建。

```bash
npm test
npm run build
```

两批合成 EDC 用例覆盖导入预览、给药及检验修订、Query 历史证据、访视偏离与外部编号比对，以及盲态结果范围。真实研究 TFL 对账、医学部角色验收和中心 KRI 口径仍待试点确认。 [监察验收用例](backend/tests/test_ae_review_acceptance.py)

## 仓库导航

| 位置 | 内容 |
| --- | --- |
| [`frontend/src`](frontend/src) | 工作台页面、组件、API 客户端和导航 |
| [`backend/app`](backend/app) | API、身份与对象授权、业务服务、ORM 和后台任务 |
| [`backend/schemas`](backend/schemas) | LinkML 临床数据字典和 EDC 字段映射 |
| [`backend/alembic`](backend/alembic) | 数据库迁移 |
| [`backend/skills`](backend/skills) | 医学、知识库和竞品任务说明 |

## 项目文档

| 文档 | 内容 |
| --- | --- |
| [系统设计文档](docs/系统设计文档.md) | 运行结构、模块职责、数据与权限边界、关键流程及验收范围 |
| [医学科学组需求](docs/医学科学组-需求.md) | 四大业务域的需求与术语 |
| [医学与临床监察改进建议](docs/医学与临床监察改进建议.md) | 用户交付包对照、首期改进与验收条件 |
| [医学部可用性问题诊断与改进方案](docs/医学部可用性问题诊断与改进方案.md) | 早期诊断和分阶段试点目标 |
| [业务与关键技术拆解](docs/业务与关键技术拆解.md) | 早期业务与技术分析背景 |
