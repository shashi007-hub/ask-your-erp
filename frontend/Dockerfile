# Dev image: ng serve with the /api proxy. Build context: frontend/.
# Angular 22 needs Node >= 24.15; this tag tracks the latest 24.x.
FROM node:24-bookworm-slim

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-fund --no-audit

COPY . .
EXPOSE 4200
# --poll: Docker Desktop does not forward file events reliably.
CMD ["npx", "ng", "serve", "--host", "0.0.0.0", "--port", "4200", "--poll", "1000"]
