# 听书平台智能客服（audiobook-customer-service）

由「AI 电商小二」改编而来的听书平台智能客服实战项目。原版项目完整保留，本仓库是独立的新项目：
业务后台换成听书平台（`Desktop/audio-data`，MySQL + 54 张业务表），客服系统改为面向专辑、订单、退款、会员权益、收听进度场景。

## 架构

```
┌──────────────────────┐   X-User-Id    ┌─────────────────────────────┐
│  audio-data 业务后台  │ ◄───────────── │  ai-service   (127.0.0.1:8011)│
│  FastAPI + MySQL     │                │  LangChain Agent + 工具 + 校验 │
│  127.0.0.1:8005      │                └──────────────▲──────────────┘
└──────────────────────┘                               │ 内部调用（JWT + 内部令牌）
                                                       │
┌──────────────────────────────────────────────────────┴──────────────┐
│  customer-service (127.0.0.1:8010)                                  │
│  会话 / 消息 / 回合 / 人工工单 / 实时事件 / WebSocket / 演示登录       │
│  MySQL  audiobook_customer_service     Redis 127.0.0.1:6379          │
└─────────────────────────────────────────────────────────────────────┘
```

- **audio-data**：听书平台业务服务（原封不动），提供专辑搜索、详情、订单、退款、权益、VIP 套餐、收听进度、工单等接口。
- **customer-service**：面向用户的对话入口与人工客服工作台，AI 模式消息经 `AIWorker` 转发给 AI 服务（SSE 流式增量 → Redis → WebSocket）；转人工后进入工单流。
- **ai-service**：LangChain Agent。Jev 前置判断 → 加载领域技能 → 调用业务工具 → 五阶段校验（事实/动作/语义护栏）→ 返回五字段结果。

## 与原版的差异（改编点）

| 主题 | 原版（电商小二） | 本项目（听书平台） |
| --- | --- | --- |
| 业务后台 | ecommerce-service :8001（VM） | audio-data :8005（本机 MySQL） |
| 认证 | 电商服务签发 JWT | customer-service 自建注册 / 密码登录（PBKDF2 哈希）+ 演示账号；注册账号会话身份 `member_<id>`，同时绑定听友档案 100–499 |
| 数据库 | PostgreSQL | MySQL 8（`mysql+aiomysql`），JSON 字段替代 JSONB，时间统一无时区 UTC |
| AI 工具 | 商品/订单/物流/售后 | 专辑搜索与详情、订单、退款、会员套餐、权益、收听进度、知识库 |
| 领域技能 | 商品/订单/物流/政策/售后 | 内容/订单/退款/会员/收听/政策（6 个） |
| 回复下发 | 一次性 JSON 返回 | SSE 增量下发 + Redis/WebSocket 实时渲染，校验重试时发送 reset |
| 页面动作 | 取消订单/改地址/申请售后 | 取消订单/申请退款 |
| 知识库 | 商城售后政策 PDF | 听书平台退款与会员规则（支持 PDF/Markdown/TXT 上传） |

## 目录结构

```
audiobook-customer-service/
├── customer-service/          # 会话与人工转接服务 :8010
│   └── atguigu/
│       ├── app/{routers,services,worker,models}/
│       ├── common/            # settings / utils / event_loop
│       ├── infrastructure/    # db（MySQL）/ redis_client
│       └── main.py
├── ai-service/                # AI 服务 :8011
│   └── atguigu/
│       ├── agent/
│       │   ├── llm/           # 主备模型、结构化输出、提示词
│       │   └── harness/       # 工具、技能、动作、中间件、校验器、执行器
│       ├── app/               # 内部运行接口、管理端、轨迹模型
│       ├── infrastructure/    # db / audio-data 客户端
│       └── main.py
├── frontend/                  # 双前端（Vue 3 + Vite，清新淡雅浅色主题）
│   ├── user-frontend/         # 用户端 :5180  书阁 / 订单 / 退款 / 客服对话
│   │   └── src/{views,components,api.js,session.js,router.js,format.js,styles.css}
│   └── admin-frontend/        # 管理端 :5181  客服工作台 + 管理后台
│       └── src/{App.vue,AdminDashboard.vue,api.js,session.js,styles.css}
├── docs/
│   └── 小满听书平台退款与会员服务规则.md   # 知识库上传文件
└── README.md
```

## 环境要求

- Python 3.12 + [uv](https://docs.astral.sh/uv/)
- Node.js 18+（前端 Vite）
- MySQL 8（本机 3306），账号密码见下方 `.env`
- Redis（本机 6379）
- 听书平台业务后台：`Desktop/audio-data`（已完成建库和数据生成）

## 快速开始

### 1. 启动业务后台 audio-data（:8005）

```bash
cd ~/Desktop/audio-data
# 本机 MySQL root 密码为 123456（模板 .env 中为 123321，用环境变量覆盖，不改动项目文件）
DB_PASSWORD=123456 uv run init_db.py                    # 首次
DB_PASSWORD=123456 uv run -m generate.main --profile smoke   # 生成演示数据
APP_PORT=8005 DB_PASSWORD=123456 uv run -m app.main     # 启动
```

### 2. 初始化客服与 AI 两个数据库（首次）

```bash
cd customer-service && uv sync && uv run python -m atguigu.infrastructure.db
cd ../ai-service     && uv sync && uv run python -m atguigu.infrastructure.db
```

注意：两个 `infrastructure.db` 的 `__main__` 会 **drop & create** 本服务的表，不要把 `DATABASE_URL` 指向业务库。

### 3. 启动服务

```bash
# 终端 1：AI 服务 :8011
cd ai-service && uv run python -m atguigu.main

# 终端 2：客服服务 :8010
cd customer-service && uv run python -m atguigu.main
```

### 4. 注册与密码登录

用户端登录页提供「登录 / 注册」两个 Tab，注册成功直接签发 JWT 并进入书阁。

- 账号存于 customer-service 自己的 `service_users` 表，密码使用 PBKDF2-HMAC-SHA256（260000 次迭代 + 随机盐）存储。
- 注册账号的会话身份为 `member_<id>`（如 `member_1`），账号之间会话互相隔离；同时按注册顺序绑定一个真实听友档案（audio-data 用户 100–499 循环复用），订单、会员等业务数据取自该档案。
- 登录响应额外返回 `audio_user_id`，前端业务页面用它请求 audio-data；AI Worker 调 ai-service 前也会把 `member_<id>` 解析成绑定的听友 ID，保证 AI 与页面看到的数据一致。
- 早期版本保存的本地会话可能缺少 `audio_user_id`，前端启动时会自动调用 `GET /api/v1/auth/me` 补全后再渲染页面，无需重新登录。
- `agent_001` / `admin_001` 仍为演示账号（固定 token），无需注册。

```bash
# 注册（返回 JWT 与 audio_user_id）
curl -X POST http://127.0.0.1:8010/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"demo_user","password":"secret123","nickname":"听友小明"}'

# 密码登录
curl -X POST http://127.0.0.1:8010/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"demo_user","password":"secret123"}'
```

用户名 3-32 位字母、数字或下划线，密码 6-64 位，昵称可省略（默认用户名）。清空测试注册账号：`DELETE FROM service_users; ALTER TABLE service_users AUTO_INCREMENT = 1;`

### 5. 演示账号

| username | 角色 | 映射 |
| --- | --- | --- |
| `user_001` | 普通用户 | audio-data 用户 2（听友000002，有 VIP 订单、退款单、会员权益） |
| `user_002` | 普通用户 | audio-data 用户 16（有退款记录） |
| `user_003` | 普通用户 | audio-data 用户 3 |
| `agent_001` | 客服 | 人工工作台 |
| `admin_001` | 管理员 | 管理后台（指标 / AI 轨迹 / 知识库） |

```bash
# 获取 token
curl -X POST http://127.0.0.1:8010/api/v1/auth/demo-token \
  -H "Content-Type: application/json" -d '{"username":"user_001"}'

# 发送消息
curl -X POST http://127.0.0.1:8010/api/v1/chat/messages \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"message_id":"m1","type":"text","content":{"text":"查一下我的订单"}}'

# 查看对话历史
curl http://127.0.0.1:8010/api/v1/chat/history -H "Authorization: Bearer <token>"
```

### 6. 知识库

```bash
# 用 admin_001 的 token 上传
curl -X POST http://127.0.0.1:8011/api/v1/knowledge/upload \
  -H "Authorization: Bearer <admin token>" \
  -F "file=@docs/小满听书平台退款与会员服务规则.md"
```

然后向客服提问“你们的退款规则是什么”，AI 会走 `policy_service` 技能调用知识库回答。

### 7. 实测经验

- 回复时延主要取决于模型：课程原版 `LLM_MODEL=deepseek-flash` 是思考模型（先输出思维链再回答），单次调用 10~80 秒，容易触发 30 秒超时并自动转人工；本项目已改为 `LLM_MODEL=deepseek-chat`（非思考版），实测单轮回复 2~6 秒（含工具调用）。思考模式已在代码层全部关闭：主模型请求带 `thinking: {"type": "disabled"}`，Qwen 兜底模型带 `enable_thinking: false`。
- `POST /chat/messages` 只返回 204，回复需轮询 `GET /chat/history` 获取，不要发完立刻读（会读到上一条旧消息）。
- 消息防抖：`MESSAGE_MERGE_DELAY_MS=800` 内连续发送的消息会合并为一个回合；上一回合还在处理时又发新消息，旧回合会被标记 `SUPERSEDED`，AI 只回答最新消息。
- 超时阶梯：customer-service `AI_TIMEOUT_SECONDS=120`、ai-service `LLM_TIMEOUT_SECONDS=30`；AI 连续失败会自动降级转人工（会话变 `QUEUED` 并生成工单），人工结单后会话恢复 AI 模式。
- `ai-service/.env` 的 `TYPESAFE_API_KEY` 为空时，Jev 语义护栏自动跳过（日志有告警），其余功能不受影响；填入有效 key 后重启即启用。
- Git Bash 的 curl 直接 `-d` 中文会因 GBK 编码乱码导致 400，建议用 PowerShell 或把 JSON 写入文件后 `-d @msg.json`。
- 重置数据：对两个服务执行 `uv run python -m atguigu.infrastructure.db` 会 drop & create 各自的表，清空全部会话与测试数据。
- 流式实测（`deepseek-chat`）：直连 SSE 首包 1.8 秒、整轮 2.4 秒、220 个 delta；浏览器端约 2 秒内完成 821 字的增量渲染（522 个不同长度），正式消息随后落库、流式气泡自动移除，回合 `attempts=1` 一次完成。

### 8. 流式输出（SSE → Redis → WebSocket）

```
ai-service（SSE）              customer-service（AIWorker）          user-frontend（:5180）
POST /internal/.../stream     消费 SSE 并转发 Redis 频道              WS 收到 message.stream
event: delta  ────────────►   user_id 频道 ───────────────────►   追加渲染 .bubble-streaming
event: reset  ────────────►   message.stream.cancel ──────────►   清空气泡（校验重试）
event: final  ────────────►   消息落库 + 实时事件 ────────────►    移除气泡，渲染正式消息
```

- ai-service：`start_run_stream` 用 LangGraph `astream(stream_mode=["messages","values"])` 消费结构化输出工具调用的增量参数，`StructuredTextExtractor` 从 JSON 片段中实时提取 `text` 字段并经 SSE 下发；流结束后仍执行完整五阶段校验，校验不过自动携带失败原因重试，重试前发送 `reset`。
- customer-service：`AIWorker` 边消费 SSE 边把增量发布到 Redis 频道（按 `user_id`），`message.stream` 事件携带 `stream_id`（回合 ID）；回合状态最终非 COMPLETED 时补发 `message.stream.cancel`，前端据此清空气泡。流式增量不落 `realtime_events` 表，正式消息仍一次性入库。
- 前端：收到 `message.stream` 增量追加渲染，气泡尾部闪烁光标；收到正式消息事件后移除流式气泡。
- 关键事务约束：流式路径不能在整段 LLM 流期间持有 ORM Session，否则 `agent_traces` 行被长事务锁住，工具子表 `agent_tool_calls` 插入的外键校验会等待并最终报 `(1205, 'Lock wait timeout exceeded')`。实现上 trace 创建、每轮校验、收尾各用独立短事务。

## 前端（用户端 :5180 / 客服工作台 :5181）

按课程前端架构实现的双前端：Vue 3 `<script setup>` + Vite，自写 mini history 路由（无 vue-router），`marked` + `DOMPurify` 渲染 AI 回复，原生 WebSocket 指数退避重连。课程旧前端 :5173/:5174 不受影响，可同时运行。

```bash
# 用户端 :5180
cd frontend/user-frontend && npm install && npm run dev

# 客服工作台 :5181
cd frontend/admin-frontend && npm install && npm run dev
```

Vite 代理（audio-data 未开 CORS，浏览器请求统一走代理）：

| 前端 | 路径前缀 | 目标 | 说明 |
| --- | --- | --- | --- |
| :5180 | `/cs-api` | `127.0.0.1:8010` | 客服 API + WebSocket（ws:true） |
| :5180 | `/audio-api` | `127.0.0.1:8005` | 业务接口，请求头自动携带 `X-User-Id` |
| :5181 | `/cs-api` | `127.0.0.1:8010` | 工单 API + WebSocket |
| :5181 | `/ai-api` | `127.0.0.1:8011` | 管理后台：指标 / 运行轨迹 / 知识库 |

页面一览：

- **用户端**：登录 / 注册（也可用演示账号一键进入）→ 书阁（专辑列表 / 分类筛选 / 排序 / 加载更多，封面按 albumId 生成渐变）→ 订单 / 订单详情 → 退款（实时校验可退数量与剩余金额）→ 取消订单（提交客服工单）→ 客服对话（WS 流式接收 AI 回复并逐字渲染，最终渲染五字段、选项按钮与页面动作跳转，顶部展示 AI / 排队 / 人工模式）。
- **管理端**：登录页提供两个入口 —— `agent_001` 进入客服工作台（工单队列 → 接单 → 查看会话并回复 → 结束服务），`admin_001` 进入管理后台：
  - 服务概览：会话总数 / 工单总数 / 排队中 / 人工服务中（每 30 秒自动刷新）
  - AI 运行指标：运行次数 / 平均时延 / 输入与输出 Tokens
  - 最近运行轨迹：状态（已答复 / 澄清 / 婉拒 / 转人工 / 失败）、模型、时延、Tokens，点击查看回复内容与工具调用明细
  - 知识库：文档列表与内容预览，支持 PDF / Markdown / TXT 上传

体验路径：浏览器开两个窗口，一个用 `user_001` 登录 :5180 发起咨询并说“转人工”，另一个用 `agent_001` 登录 :5181 接单回复，可完整走通转人工闭环；用 `admin_001` 登录同一入口即可查看后台数据。

设计基调：米白纸感背景（`#f7f5ef`）+ 青绿主色（`#4f7d6d`）+ 琥珀点缀（`#c5a05e`），标题用衬线字体，浅色卡片软阴影，整体清新淡雅。

## 核心接口

### customer-service :8010

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/auth/demo-token` | 演示账号换取 JWT |
| POST | `/api/v1/auth/register` | 注册账号（返回 JWT 与绑定的 `audio_user_id`） |
| POST | `/api/v1/auth/login` | 用户名 + 密码登录 |
| GET | `/api/v1/auth/me` | 当前登录用户信息（含 `audio_user_id`） |
| POST | `/api/v1/chat/messages` | 发送消息（204） |
| GET | `/api/v1/chat/history` | 当前用户全部会话消息 |
| GET | `/api/v1/handoffs` | 有效工单列表（staff） |
| POST | `/api/v1/handoffs/{id}/accept` | 客服接单（staff） |
| POST | `/api/v1/handoffs/{id}/messages` | 客服回复（staff） |
| POST | `/api/v1/handoffs/{id}/resolve` | 结束人工服务（staff） |
| GET | `/api/v1/admin/metrics` | 会话/工单统计（admin） |
| WS | `/api/v1/realtime` | 实时事件订阅（首帧发 token） |

### ai-service :8011

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/internal/v1/agent/runs` | 内部运行入口（JWT + `X-Internal-Service-Token`） |
| POST | `/internal/v1/agent/runs/stream` | 流式运行入口（SSE：`delta` / `reset` / `final` / `error`） |
| POST | `/api/v1/knowledge/upload` | 上传知识库文件（admin，支持 PDF/MD/TXT） |
| GET | `/api/v1/knowledge` | 知识库列表（admin） |
| GET | `/api/v1/admin/metrics` | 模型调用指标（admin） |
| GET | `/api/v1/runs` | 最近 30 条运行轨迹（admin） |
| GET | `/api/v1/runs/{trace_id}` | 轨迹详情与工具调用（admin） |

## AI 能力说明

- **6 个领域技能**：`content_service`、`order_service`、`refund_service`、`membership_service`、`listening_service`、`policy_service`，由 `SkillScopeMiddleware` 按当前技能裁剪可用工具。
- **五字段输出**：`reply_type / text / summary / choices / page_action`。
- **校验链**：ANSWER 需通过事实校验（回复中的订单号、金额、状态必须有工具证据）、动作校验（页面动作必须经 `get_order` 确认且状态允许）、Jev 语义护栏（未配置 key 时自动跳过）。
- **转人工**：`REQUEST_HANDOFF` 或 AI 连续失败自动降级，生成 `handoffs` 工单并切换会话为 `QUEUED`，客服接单后进入 `HUMAN` 模式，结束后回到 `AI`。
- **主备模型**：DeepSeek 主模型 + 通义千问备用模型（`ModelFallbackMiddleware`）。
