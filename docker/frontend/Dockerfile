# 正式環境只送 vite build 的靜態檔（runner），不跑 Vite dev server：
# 2026-12 入侵事件中，對外的 Vite dev server（/@id、/@fs）被拿來讀檔與植入後門。
# runner 必須是最後一個 stage，沒指定 target 時 build 出來的才會是正式版。

FROM node:24-alpine AS builder

WORKDIR /app
RUN corepack enable

COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY frontend/ ./

# VITE_* 在 build 時寫進 bundle，改值要重新 build，重啟容器不會生效。
ARG VITE_PUBLIC_ALLOWED_PAGES=jti
ARG VITE_PUBLIC_RESTRICTED_HOSTS=
ARG VITE_HCIOT_EXTERNAL_LINK_URL=
ARG VITE_APP_VERSION=
ENV VITE_PUBLIC_ALLOWED_PAGES=$VITE_PUBLIC_ALLOWED_PAGES \
    VITE_PUBLIC_RESTRICTED_HOSTS=$VITE_PUBLIC_RESTRICTED_HOSTS \
    VITE_HCIOT_EXTERNAL_LINK_URL=$VITE_HCIOT_EXTERNAL_LINK_URL \
    VITE_APP_VERSION=$VITE_APP_VERSION

RUN pnpm build


# 本機開發用（docker-compose.dev.yml 指定 target: dev）：nginx + Vite dev server，
# 原始碼由 volume 掛入。不要部署到對外的主機。
FROM node:24-alpine AS dev

WORKDIR /app
RUN apk add --no-cache "nginx>=1.30.7" gettext && \
    corepack enable && \
    mkdir -p /var/lib/nginx/tmp/client_body /run/nginx /app/node_modules && \
    chown -R node:node /app

COPY docker/frontend/nginx.conf.template /etc/nginx/nginx.conf.template
COPY docker/frontend/root-dev.conf /etc/nginx/frontend-root.conf
COPY docker/frontend/start-dev.sh /start.sh
RUN chmod +x /start.sh

CMD ["/start.sh"]


FROM alpine:3.24 AS runner

# nginx >= 1.30.7 修補 HTTP/2 CVE（見 c3ad225）。
# 整個容器以 nginx 使用者執行：start.sh 要寫 http.d/default.conf，nginx 要寫
# /run/nginx（pid）、/var/lib/nginx（暫存）、/var/log/nginx，這些都歸 nginx。
# 非 root 只能聽 1024 以上的埠，PORT 預設 8008、正式機 8913。
RUN apk add --no-cache "nginx>=1.30.7" gettext && \
    mkdir -p /run/nginx && \
    sed -i '/^user nginx;/d' /etc/nginx/nginx.conf && \
    chown -R nginx:nginx /run/nginx /var/lib/nginx /var/log/nginx /etc/nginx/http.d

COPY docker/frontend/nginx.conf.template /etc/nginx/nginx.conf.template
COPY docker/frontend/root-static.conf /etc/nginx/frontend-root.conf
COPY docker/frontend/start.sh /start.sh
RUN chmod +x /start.sh

COPY --from=builder /app/dist /usr/share/nginx/html

USER nginx

CMD ["/start.sh"]
