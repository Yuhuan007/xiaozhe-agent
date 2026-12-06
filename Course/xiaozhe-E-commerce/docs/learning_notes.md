# 项目学习笔记

## 对话答疑与实践经验

### 2026-11-01 10:10｜记忆模块、Planner、上下文管理是不是项目自研

#### 用户问题 / 本次改动
项目自己设计了记忆模块、planner、上下文管理吗？本次只做代码阅读，未修改业务代码。

#### 解答 / 知识：具体知识点
- 结论：三块都是课程自己写的教学级模块，没有引入 mem0、zep、`ConversationBufferMemory`、`RunnableWithMessageHistory` 这类现成组件；只借 LangChain 调模型、借 LangGraph 搭售后流程。
- 记忆模块（第 32 课）：手写 `SessionMemoryStore`，存储是进程内字典 `SESSION_MEMORIES` + `SESSION_MEMORY_OWNERS` + `RLock`；重点是写入策略——手机号、地址、身份证、审批令牌、系统提示词一律拒写，低风险偏好（如颜色）单列。
- Planner（第 25 课 → 第 41 课）：第 25 课规则优先（置信度 ≥ 0.85 直接返回），不足才问模型，模型输出还要过白名单；第 41 课改成模型优先，但模型只产出「候选」，最终 RoutePlan 由服务端装配，并叠加退款/退货/安全等确定性护栏。
- 上下文管理（第 33—36 课 → 第 41 课）：页面运行时上下文与用户自述分离 → 按来源可信度做冲突裁决 → 确定性规则压缩（保护项永不丢、token 预算、最近窗口）→ 组装时做注入检测。
- 框架边界：LangGraph `StateGraph` 只用在售后 workflow；LangChain `create_agent` 只用在只读工具闭环；模型调用走 RunnableSequence，但 RoutePlan、Trace、Report 都是自研 Pydantic 结构。

#### 运行逻辑：谁做什么
- 用户请求进来，Agent 先做规则意图识别 → 调 `RouteModelClient.plan_route_candidate` 拿模型候选 → `_apply_route_guard` 用确定性护栏覆盖高风险路由 → `build_route_plan` 生成最终计划。
- 同一轮里 `build_context` 先读 Session Memory、再按「显式订单 > 页面上下文 > 记忆」选订单，压缩历史后拼出模型上下文；回答生成完再 `update_memory` 按策略写回。

#### 本次主功能调用链
- `agent-course-versions/lesson-41-final-rehearsal/backend/agents/customer_service_agent.py::ChatServiceAgent.chat` → 编排本轮
- `agent-course-versions/lesson-41-final-rehearsal/backend/models/router_client.py::RouteModelClient.plan_route_candidate` → 模型只给候选
- `agent-course-versions/lesson-41-final-rehearsal/backend/agents/customer_service_agent.py::_apply_route_guard` → 确定性护栏
- `agent-course-versions/lesson-41-final-rehearsal/backend/context/builder.py::build_context` → 选订单、压缩历史、拼模型上下文
- `agent-course-versions/lesson-41-final-rehearsal/backend/context/builder.py::current_memory` / `update_memory` → 读/写短期记忆

#### 验证结果与边界
- 代码阅读确认（未启动服务实测）：第 41 课 `state/session_state.py` 注释明确这些全局对象只是本地快照观察，不是生产持久化；真实系统要放 Redis/DB，并处理过期、并发、权限与清理。
- 注意：部分课程文件顶部有 `from langgraph.graph import ...` 之类模板残留 import，不能据此判断使用了 LangGraph，要看实际调用点。

#### 动手理解
把第 32 课 `session_memory.py::contains_sensitive_or_high_risk_text` 临时改成只拦手机号，再发一条含「地址」的消息，观察 `memory_update` 里 accepted 的变化，理解「写入策略」和「读取策略」是两件事。

### 2026-11-01 10:10｜第 24 课（MCP Tool Use）对第 23 课改了什么

#### 用户问题 / 本次改动
第 24 课代码改造对比，以及这个升级带来的效果提升。本次只做代码阅读，未修改业务代码。

#### 解答 / 知识：具体知识点
- 第 23 课补的是「工具执行前后怎么治理」（Hooks 前置校验、Observation、降级）；第 24 课补的是「工具能力从哪来、边界和口径写在哪」，把散落的工具定义收成 MCP 风格的 Tool + Resource + Prompt 目录。
- 新增 `backend/mcp_catalog/catalog.py`：3 个只读工具（物流、库存、退款进度，带 risk_level、read_only、参数 schema）、4 条边界 Resource（如「物流工具不能编造包裹位置」）、2 条 Prompt 口径（Observation 压缩、高风险转人工），并提供 `binding_summary` 汇总本轮绑定关系。
- Agent 不再硬编码工具清单，改为从 `MCP_CATALOG.to_tool_specs()` 发现工具；高风险请求直接返回 handoff 边界资源、不调工具；绑定摘要写进 `session_state.mcp`。
- `tools/contracts.py` 变薄：`ToolSpec` 由 MCP 定义生成，减少重复声明；`hooks/manager.py` 仍负责规划、执行、Observation 的治理。

#### 运行逻辑：谁做什么
- MCP 目录只负责「能力描述」（有哪些工具、风险多高、边界资料和口径是什么）；真正决定调不调、怎么校验、怎么降级，仍归 Tool Use 链路和 Hooks。
- 因此这课是「能力目录化」，不是接入了真的 MCP 协议服务。

#### 本次主功能调用链
- `agent-course-versions/lesson-24-mcp-tool-use/backend/agents/customer_service_agent.py::chat` → 发现工具、规划、执行、治理
- `agent-course-versions/lesson-24-mcp-tool-use/backend/mcp_catalog/catalog.py::MCPCatalog.to_tool_specs` → 目录转内部工具定义
- `agent-course-versions/lesson-24-mcp-tool-use/backend/mcp_catalog/catalog.py::MCPCatalog.binding_summary` → 生成本轮工具/资源/提示词绑定摘要
- `agent-course-versions/lesson-24-mcp-tool-use/backend/hooks/manager.py::HookManager` → 调用前后治理

#### 验证结果与边界
- 代码阅读确认（未启动服务实测）。`catalog.py` 文件注释写明这是本地 MCP 风格目录模拟，没有 JSON-RPC/stdio 的真 MCP server，不能当作协议接入证明。
- 可观察信号：`session_state.mcp` 的 `tool_source`、`selected_tool`、`resources`、`prompts`、`boundary`。

#### 动手理解
在 `binding_summary` 里把 `risk_level == "high"` 分支的返回改一句话，再发一条退款请求，观察 `session_state.mcp.boundary` 与工具调用次数是否变化，理解「目录描述」与「执行治理」的分工。

### 2026-11-01 10:20｜Pydantic 校验失败为什么返回 422 Unprocessable Entity

#### 用户问题 / 本次改动
Pydantic 校验失败发送的 422 Unprocessable Entity 是什么意思？本次只做解释和一次实测，未修改业务代码。

#### 解答 / 知识：具体知识点
- 大白话：服务器听懂了你的请求，但内容不合格，所以拒绝处理。像快递单填了、却漏了收件人电话，快递员拒收。
- 422 是 HTTP 状态码：4xx 表示请求方的问题，5xx 表示服务器内部问题；422（Unprocessable Entity，无法处理的实体）专门表示「格式对、语义不合格」。
- FastAPI 在调用业务函数之前，先用 Pydantic（Python 数据校验库）按模型校验请求体；不合格就直接返回 422，业务代码根本不执行，所以不会产生 trace、不会计费、没有副作用。
- 422 的响应体是 `{"detail": [...]}`：`loc` 是出错位置（body→字段名），`type` 是错误类型（missing、string_type、literal_error 等），`msg` 是人话说明，`input` 是你传的原值。

#### 运行逻辑：谁做什么
- FastAPI 收到 `POST /chat`，先用 `ChatRequest` 校验 body：缺字段、类型不对、枚举不在允许范围，就生成 `RequestValidationError` 并返回 422；校验通过才调用 `agent.chat`。

#### 本次主功能调用链
- `agent-course-versions/lesson-41-final-rehearsal/backend/api/routes.py::chat` → 声明 `request: ChatRequest`，校验由 FastAPI 完成，不是手写 if
- `agent-course-versions/lesson-41-final-rehearsal/backend/api/schemas.py::ChatRequest` → 用它定义哪些字段必填（`Field(...)`）
- 校验失败时：FastAPI 默认异常处理直接产出 422 响应，未进入 `Lesson41Agent.chat`

#### 验证结果与边界
- 助手实测（2026-11-01 10:19，Asia/Tokyo）：用 `TestClient` 向第 41 课 app 发一条缺字段请求，返回 `status: 422`，`detail` 里两条 `missing`，分别是 `runtime_user_id` 和 `user_message`。
- 边界 1：422 只发生在 HTTP 入口。`RoutePlanCandidate` 上的 `strict=True, extra="forbid"` 是校验模型输出，失败走 agent 内部回退，不会变成 HTTP 422。
- 边界 2：业务性拒绝（如「订单不存在」「无法退款」）通常是 200 + 文案，不是 422；看到 422 先怀疑请求字段，不要先怀疑业务逻辑。

#### 动手理解
把 `ChatRequest` 中 `user_message` 的 `Field(...)` 改成 `Field(default="")`，再发同一条请求，观察 422 是否消失、agent 是否开始执行——理解「422 是入口门禁，不是业务回答」。

### 2026-11-01 11:44｜浏览器把 JSON 发给 Agent 后端，中间经历了什么；HTTP 与 TCP 各管什么

#### 用户问题 / 本次改动
前端浏览器把一段 JSON 数据发给 Agent 后端，这中间经历了什么？HTTP 和 TCP 分别扮演什么角色？本次只做解释和一次实测，未修改业务代码。

#### 解答 / 知识：具体知识点
- 大白话：JSON 是货物，HTTP 是快递单（写清寄给谁、什么内容、要回执），TCP 是运输车队和签收流程（保证包裹按顺序、不丢件地送到）。
- 分层：JSON 字符串 → HTTP 报文（请求行、头、空行、body）→ TCP 段（端口、序号、重传）→ IP 包（地址）→ 本机回环。
- HTTP 只定义「消息长什么样、谁先说话、状态码什么意思」；TCP 只保证「字节可靠有序地送达」，不关心内容是不是 JSON。
- 前端和后端不同源（页面 5173、接口 8000），且请求带 `Content-Type: application/json`，所以浏览器会先发一次 `OPTIONS` 预检，后端 CORS 中间件同意后才发真正的 POST。

#### 运行逻辑：谁做什么
- 浏览器：解析 URL（http、localhost、8000、/chat）→ 查 DNS/本地 hosts 得到 127.0.0.1 → 发起连接 → 先 OPTIONS 预检 → 再发 POST 报文 → 收到响应后交给 `response.json()` 解析。
- TCP：三次握手建立「浏览器随机端口 ↔ 8000」的连接，负责把请求字节流按序、可靠送到，必要时重传。
- uvicorn：在 8000 监听，接受连接，按 HTTP 解析报文，交给 FastAPI 路由和 Pydantic 校验，最后把响应写成 HTTP 报文发回。

#### 本次主功能调用链
- `frontend/src/hooks/useAgentChat.ts::sendMessage` → `JSON.stringify` 组 body，`fetch(\`${AGENT_BASE_URL}/chat\`)` 发出 POST
- 浏览器网络栈 → OPTIONS 预检 → TCP 握手 → HTTP 请求报文
- `agent-course-versions/lesson-41-final-rehearsal/backend/main.py` → uvicorn 监听 `0.0.0.0:8000`
- `agent-course-versions/lesson-41-final-rehearsal/backend/api/routes.py::chat` → 路由 + Pydantic 校验 + `Lesson41Agent.chat`

#### 验证结果与边界
- 助手实测（2026-11-01 11:43，Asia/Tokyo，临时把第 41 课 app 起在 8010 避免占用 8000，测完已关闭并确认端口释放）：
  - `OPTIONS /chat`（带 `Origin: http://localhost:5173`）返回 `200 OK`，含 `access-control-allow-origin: *`、`access-control-allow-methods`、`access-control-max-age: 600`；
  - `curl -v` 显示 TCP 已建立：`Established connection to 127.0.0.1 (127.0.0.1 port 8010) from 127.0.0.1 port 58608`；
  - 请求行是 `POST /chat HTTP/1.1`，带 `Host`、`Content-Type: application/json`、`Content-Length: 26`；
  - 响应行是 `HTTP/1.1 422 Unprocessable Content`（老叫法 Unprocessable Entity，RFC 9110 改叫 Content，同一个 422）。
- 边界 1：HTTP/1.1 和 HTTP/2 跑在 TCP 上；HTTP/3 跑在 QUIC/UDP 上，本项目是 HTTP/1.1。
- 边界 2：`localhost` 也走完整 TCP/IP 栈（回环网卡），不是「直接函数调用」；只是不出物理网卡。
- 边界 3：浏览器同源策略与 CORS 只在浏览器里生效，curl/服务端调用不受影响，所以 curl 不带 Origin 也能通。

#### 动手理解
打开 DevTools 的 Network 面板，点一次发送，能看到 `OPTIONS` 和 `POST` 两条记录；点开 POST 看 Headers 和 Payload，再对照 `useAgentChat.ts` 里 `JSON.stringify({...})` 的字段，理解「代码里的对象」和「网线上的字符串」是同一份数据的两种形态。顺带试：给 Vite 配一个 `/chat` 代理，请求会变同源，预检就消失（属于可选的规划，不是当前实现）。
