# Shanye Zhixing

The project is organized as a separated frontend/backend application.

## Structure

- `frontend/`: Vue + Vite web application.
- `backend/`: FastAPI application, API routers, services, models, scripts, static uploads, and Python dependencies.
- root: shared deployment files, environment files, Nginx config, and product documentation.

## Development

Start the backend:

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server proxies `/api` and `/static` requests to `http://127.0.0.1:8000`.

## Build

```bash
cd frontend
npm run build
```

When `frontend/dist` exists, the FastAPI app serves the built SPA from the project root's `frontend/dist` directory.

## Knowledge Base and RAG

The static knowledge base is organized under `backend/knowledge_base/` by platform, safety, outdoor, and community topics. Each document records its source, scope, review date, and trust level. It is curated guidance, not a real-time weather, scenic-area, or rescue feed.

The LangGraph RAG workflow combines FAISS retrieval from these Markdown documents with live, approved records from published routes, listed products, and published top-level Q&A entries. Prices and stock are read from the database at query time and are never written into the permanent vector index. Database failures degrade to static retrieval so chat remains available.

After editing Markdown files, rebuild the local index from the project root:

```bash
python backend/scripts/rebuild_vector_store.py
```

The embedding API configured by `EMBEDDING_API_KEY` (or `LLM_API_KEY`) must be available when rebuilding. Always verify current weather, access restrictions, and emergency instructions with local official sources before an outing.
