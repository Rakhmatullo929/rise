# syntax=docker/dockerfile:1
# Сайт Rise (Next.js). Цели: dev — next dev для docker compose, prod — собранный standalone-сервер.

FROM node:26-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
COPY web/package.json web/
COPY packages/api-client/package.json packages/api-client/
COPY packages/shared/package.json packages/shared/
COPY packages/tokens/package.json packages/tokens/
COPY e2e/package.json e2e/
RUN --mount=type=cache,target=/root/.npm npm ci --no-audit --no-fund
ENV NEXT_TELEMETRY_DISABLED=1

FROM deps AS dev
COPY packages packages
COPY web web
WORKDIR /app/web
EXPOSE 3000
CMD ["npx", "next", "dev", "--hostname", "0.0.0.0", "--port", "3000"]

FROM deps AS build
# Адрес фото товаров: next/image разрешает загрузку только с него.
ARG MEDIA_URL=http://localhost:8000/media/
ENV MEDIA_URL=$MEDIA_URL
COPY packages packages
COPY web web
RUN npm run build -w @rise/web

FROM node:26-alpine AS prod
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S rise && adduser -S rise -G rise
COPY --from=build --chown=rise:rise /app/web/.next/standalone ./
COPY --from=build --chown=rise:rise /app/web/.next/static ./web/.next/static
COPY --from=build --chown=rise:rise /app/web/public ./web/public
USER rise
EXPOSE 3000
CMD ["node", "web/server.js"]
