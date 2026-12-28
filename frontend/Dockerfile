# ---- Stage 1: Build ----
FROM node:26-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# ---- Stage 2: Serve ----
FROM nginx:1.31.11-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
# Install curl for healthcheck; run as non-root
# hadolint ignore=DL3018
RUN apk add --no-cache curl && \
    touch /var/run/nginx.pid && \
    chown nginx:nginx /var/run/nginx.pid && \
    chown -R nginx:nginx /var/cache/nginx
EXPOSE 3500
USER nginx
CMD ["nginx", "-g", "daemon off;"]
