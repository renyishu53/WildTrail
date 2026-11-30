# 山野智行

山野智行是一个面向户外徒步与旅行交流的平台，采用 Vue 3 前端和 FastAPI 后端，提供路线分享、结伴活动、问答、装备交易、订单和 AI 助手等功能。

## 项目结构

- `frontend/`：Vue 3、TypeScript、Vite 前端。
- `backend/`：FastAPI 接口、数据模型、业务服务、知识库和部署脚本。
- `backend/scripts/init_db.sql`：数据库建表脚本，不包含生产数据库数据。
- `docker-compose.yml`：主应用依赖和服务的 Docker Compose 定义。
- `docker-compose.dify.yml`：可选的 Dify 服务定义。
- `.env.example`、`.env.dify.example`：不含真实凭据的配置模板。

仓库保留 Compose 部署定义和环境变量模板，方便部署和克隆后配置。真实 `.env` 文件、证书私钥、数据库备份、运行时上传文件和构建产物不应提交；这些路径由 `.gitignore` 排除。

## 本地开发

### 配置后端

在项目根目录复制环境模板，并填写数据库、Redis、Elasticsearch 及所需 API 密钥：

```powershell
Copy-Item .env.example .env.dev
```

`.env.dev` 是本地配置文件，已经被 Git 忽略。首次启动前，请确保 MySQL、Redis 和 Elasticsearch 已运行，并按需执行 `backend/scripts/init_db.sql` 初始化空数据库。

```powershell
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 启动前端

```powershell
cd frontend
npm ci
npm run dev
```

Vite 开发服务器运行在 `http://localhost:5173`，并将 `/api` 和 `/static` 请求转发至本地后端。

## Docker 部署

复制模板为 Docker 使用的本地环境文件，填入强密码和服务密钥后启动主应用：

```powershell
Copy-Item .env.example .env.docker
docker compose --env-file .env.docker up -d --build
```

Compose 文件要求配置 `MYSQL_PASS`、`REDIS_PASS` 和 `ES_PASS`，不会提供可直接用于部署的默认密码。后端所需的短信、支付、地图和大模型服务凭据也通过 `.env.docker` 注入。

如需单独启动可选的 Dify 服务，请先生成强随机密钥并填写配置：

```powershell
Copy-Item .env.dify.example .env.dify
docker compose -f docker-compose.dify.yml --env-file .env.dify up -d
```

所有 `.env.*` 本地文件均被忽略。请勿将填写后的配置文件提交到 Git。

## 支付宝密钥

需要启用支付宝时，将应用私钥和支付宝公钥放在 `backend/alipay/`，并在本地环境文件中配置对应路径。私钥文件（例如 `.pem`）不会被 Git 跟踪，也不要粘贴到源码或提交记录中。

## 前端检查与构建

```powershell
cd frontend
npm run type-check
npm run build
```

## AI 知识库

知识库文档位于 `backend/knowledge_base/`。修改文档后，可在项目根目录运行以下命令重建本地向量索引：

```powershell
python backend/scripts/rebuild_vector_store.py
```

重建索引需要配置 `EMBEDDING_API_KEY` 或 `LLM_API_KEY`。向量索引和运行时上传内容属于本地数据，不应提交。

## 凭据安全

`.env.example` 和 `.env.dify.example` 只用于说明变量名称及格式；其中的 `<请填写>` 内容是占位符。部署前请替换为专用强凭据，并限制云服务密钥的权限。

如果凭据曾经提交或推送到远程仓库，应立即在对应服务商处禁用并轮换。改写 Git 历史不能清除其他克隆、缓存或分叉中的旧内容，也不能让已泄露的凭据自动失效。
