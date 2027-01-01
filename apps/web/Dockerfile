FROM docker.io/library/node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214

ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /workspace

RUN npm install --prefix /opt/pnpm-tool --no-save pnpm@12.31.0

COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY apps/web/package.json apps/web/package.json
COPY packages/api-client/package.json packages/api-client/package.json
RUN /opt/pnpm-tool/node_modules/.bin/pnpm install --frozen-lockfile

COPY packages/api-client/ packages/api-client/
COPY apps/web/ apps/web/

# Next.js inlines NEXT_PUBLIC_* values into the browser bundle at build time.
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
ENV NODE_ENV=production
WORKDIR /workspace/apps/web
RUN node_modules/.bin/next build \
    && mkdir -p .next/cache \
    && chown -R node:node .next

USER node

EXPOSE 3000

CMD ["node_modules/.bin/next", "start", "--hostname", "0.0.0.0"]
