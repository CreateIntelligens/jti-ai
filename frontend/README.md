# AI360 KM Frontend

React/Vite frontend for the AI360 KM multi-app chat platform. The frontend serves:

- `/` general knowledge-base chat and admin panels
- `/jti` JTI assistant, quiz, knowledge, prompt, and history UI
- `/hciot` HCIoT hospital education assistant, knowledge workspace, topics, images, and prompt UI

## Requirements

- Node 20+
- pnpm 9.15+

The root Docker setup runs this app through the frontend container and nginx. For local frontend-only work:

```bash
pnpm install
pnpm dev
```

Useful scripts:

```bash
pnpm build
pnpm lint
pnpm test
pnpm exec tsc --noEmit
```

## Environment

The production frontend container builds this app with `vite build` and serves
`dist/` from nginx; there is no Vite dev server in it. `VITE_*` values are
compiled into the bundle, so Docker Compose passes them as build args from the
root `.env`, and changing one needs `docker compose build frontend`:

```env
VITE_PUBLIC_ALLOWED_PAGES=jti
VITE_PUBLIC_RESTRICTED_HOSTS=
VITE_HCIOT_EXTERNAL_LINK_URL=
VITE_APP_VERSION=        # optional; shown as the app version, defaults to "dev" in Docker builds
```

For hot reload inside Docker, add the dev override:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build frontend
```

Files in `public/` are served as-is, so the production build context only
admits the ones listed in `docker/frontend/Dockerfile.dockerignore`. When you
add a public file, add it there too; `tests/docker/test_frontend_dockerfile.py`
fails if the list and `git ls-files frontend/public` differ.

Never use the dev override on a publicly reachable host: the Vite dev server
can read arbitrary files in the container.

## Structure

```text
src/
├── pages/                 # Route-level app pages
├── components/            # Shared and app-specific UI
├── components/hciot/      # HCIoT workspace and operator docs
├── components/jti/        # JTI settings, quiz, and knowledge UI
├── services/api/          # Typed API clients
├── hooks/                 # Shared frontend hooks
├── styles/                # App-specific and shared CSS
└── locales/               # i18n strings

tests/
├── hciot/                 # HCIoT component and API-path tests
└── *.test.ts              # Shared app tests
```

Use `pnpm` for all frontend package and script operations.
