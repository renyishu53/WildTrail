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
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server proxies `/api` and `/static` requests to `http://127.0.0.1:8001`.

## Build

```bash
cd frontend
npm run build
```

When `frontend/dist` exists, the FastAPI app serves the built SPA from the project root's `frontend/dist` directory.
