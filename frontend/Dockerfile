# ============================================
# 山野智行 - Vue3 前端 Dockerfile（多阶段构建）
# 阶段 1: Node 构建 → 阶段 2: Nginx 服务
# ============================================

# ---------- 阶段 1：构建 ----------
FROM node:22-alpine AS build

LABEL maintainer="wsrcy"
LABEL description="山野智行 Frontend Builder"

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# ---------- 阶段 2：生产运行 ----------
FROM nginx:1.27-alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

RUN nginx -t

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
