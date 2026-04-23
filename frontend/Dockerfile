FROM node:20-alpine

ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend /app/frontend
COPY data /app/data

RUN rm -rf .next
RUN npm run build

# Copy standalone output and static/public assets
RUN cp -r .next/static .next/standalone/.next/static 2>/dev/null || true
RUN cp -r public .next/standalone/public 2>/dev/null || true

EXPOSE 3000

CMD ["node", ".next/standalone/server.js"]
