FROM node:22-alpine AS builder
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci || npm install
COPY frontend ./
ARG VITE_API_URL=http://localhost:8000
ARG VITE_GENIE_URL=http://localhost:8002
ARG VITE_MCP_URL=http://localhost:8001/mcp
ENV VITE_API_URL=$VITE_API_URL \
    VITE_GENIE_URL=$VITE_GENIE_URL \
    VITE_MCP_URL=$VITE_MCP_URL
RUN npm run build

FROM nginx:1.27-alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=20s --timeout=5s --retries=3 CMD wget -qO- http://localhost:80/ || exit 1
CMD ["nginx", "-g", "daemon off;"]
