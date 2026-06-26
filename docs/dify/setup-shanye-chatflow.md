# 在本地 Docker Dify 创建山野智行对话流

这份文档用于在本地 Docker 部署的 Dify 中创建“山野智行 AI 助手”，并接入当前 FastAPI + Vue 项目。

## 当前项目接入方式

当前项目已经具备 Dify 转发层：

- 后端入口：`/api/ai/chat`
- 后端服务：`services/dify_service.py`
- Dify API：`{DIFY_BASE_URL}/v1/chat-messages`
- 响应模式：`streaming`
- 会话管理：后端把 Dify 返回的 `conversation_id` 存入 Redis，默认 24 小时 TTL。

因此 Dify 中需要创建的是一个“聊天助手/Chatflow”应用，并把应用 API Key 写入 `.env.dev` 或 `.env.prod` 的 `DIFY_API_KEY`。

## 推荐应用类型

优先选择 Dify 的“聊天助手”或“Chatflow”。

如果你的 Dify 版本界面同时提供两种入口：

- 想最快跑通：选择“聊天助手”，填入系统提示词和知识库即可。
- 想做明确节点编排：选择“Chatflow”，按下方节点创建。

## Chatflow 节点设计

### 1. 开始节点

输入变量：

- `query`：用户输入的问题。
- `user`：当前登录用户 ID，由后端调用 Dify 时传入。

### 2. 意图识别节点

使用 LLM 节点，输出 `intent`。

可选值：

- `route_recommendation`
- `equipment_checklist`
- `supply_plan`
- `safety_first_aid`
- `platform_guide`
- `general`

提示词：

```text
请判断用户问题属于哪类意图，只输出一个英文枚举值：
route_recommendation：路线推荐、路线强度、行程规划
equipment_checklist：装备搭配、装备购买建议、装备检查
supply_plan：食物、水、补给、露营物资
safety_first_aid：户外风险、急救、迷路、失温、中暑、扭伤、雷雨
platform_guide：平台功能、在哪里发布/搜索/购买/查看
general：其他

用户问题：{{query}}
```

### 3. 条件分支节点

按 `intent` 分支到不同 LLM 节点：

- 路线推荐节点
- 装备清单节点
- 物资计划节点
- 安全急救节点
- 平台导引节点
- 通用回答节点

如果你的 Dify 版本不方便做分支，可以直接用一个 LLM 节点承载完整系统提示词。

### 4. 知识检索节点

创建知识库“山野智行平台知识库”，导入：

- `docs/dify/shanye-ai-assistant-knowledge.md`
- 可选：产品需求文档中的 AI、路线、装备、二手、搭子、问答章节。

检索建议：

- Top K：3-5
- Score threshold：按模型效果调整，初始可设为 0.3-0.5
- 检索模式：混合检索优先；没有混合检索时使用向量检索。

### 5. 回答节点

所有分支最终汇总到回答 LLM 节点。

系统提示词使用：

- `docs/dify/shanye-ai-assistant-prompt.md`

回答节点需要引用知识检索结果，并遵守安全边界。

### 6. 结束节点

输出 LLM 回答内容即可。

## 最快手动创建步骤

1. 启动 Dify：

```bash
docker compose -f docker-compose.dify.yml up -d
```

2. 打开 Dify 控制台：

```text
http://127.0.0.1:5001
```

3. 创建应用：

- 应用名称：`山野智行 AI 助手`
- 应用类型：聊天助手或 Chatflow
- 开场白：使用提示词文件中的“开场白”
- 系统提示词：复制 `docs/dify/shanye-ai-assistant-prompt.md`

4. 创建知识库：

- 名称：`山野智行平台知识库`
- 导入文件：`docs/dify/shanye-ai-assistant-knowledge.md`
- 绑定到刚创建的应用。

5. 发布应用并生成 API Key。

6. 修改项目环境变量：

```env
DIFY_BASE_URL=http://127.0.0.1:5001
DIFY_API_KEY=app-你的Dify应用APIKey
```

7. 重启 FastAPI 后端。

8. 在前端悬浮 AI 窗口测试：

```text
我是新手，周末想走一条杭州附近一日徒步路线，需要带什么？
```

## 推荐测试问题

- 我是新手，周末想一日徒步，怎么选路线？
- 10 公里、爬升 700 米的新手能不能走？
- 夏天一日登山需要带多少水？
- 第一次露营需要买哪些装备？
- 徒步途中队友扭伤了怎么办？
- 二手装备在哪里发布？为什么发布后看不到？
- 我想找 2 个搭子一起走某条路线，平台里怎么操作？

## 常见问题

### 后端返回 Dify 无法响应

检查 `.env.dev`：

```env
DIFY_BASE_URL=http://127.0.0.1:5001
DIFY_API_KEY=app-xxx
```

并确认 FastAPI 进程已经重启。

### Docker Dify 无法访问

检查容器状态：

```bash
docker ps
docker compose -f docker-compose.dify.yml logs -f dify-api
```

### 前端没有逐字输出

当前后端使用 SSE 转发 Dify `data:` 行。若 Dify 返回字段名不是 `content`，需要同步调整 `frontend/src/components/AiFloating.vue` 的流式解析逻辑。

### 历史记录接口没有消息列表

当前后端 `/api/ai/history` 返回的是 Dify `conversation_id` 状态，不是完整聊天记录。前端如果期望消息列表，需要新增后端消息持久化或调用 Dify 会话消息接口。
