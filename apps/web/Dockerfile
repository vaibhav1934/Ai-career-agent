FROM docker.io/library/node:24.19.0-bookworm-slim@sha256:a9f5f7c91a432850b2a8a7797adf5eadb6c733ceed61167806cee7ea7fbc29df

ENV NODE_ENV=development \
    NEXT_TELEMETRY_DISABLED=1

WORKDIR /workspace

RUN npm install --prefix /opt/pnpm-tool --no-save pnpm@12.31.0

COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY apps/web/package.json apps/web/package.json
COPY packages/api-client/package.json packages/api-client/package.json
RUN /opt/pnpm-tool/node_modules/.bin/pnpm install --frozen-lockfile

COPY packages/api-client/ packages/api-client/
COPY --chown=node:node apps/web/ apps/web/
RUN rm apps/web/next-env.d.ts \
    && ln -s /tmp/next-env.d.ts apps/web/next-env.d.ts \
    && mkdir -p apps/web/.next \
    && chown -R node:node apps/web

USER node
WORKDIR /workspace/apps/web

EXPOSE 3000

CMD ["/opt/pnpm-tool/node_modules/.bin/pnpm", "--filter", "career-agent-web", "dev", "--hostname", "0.0.0.0"]
