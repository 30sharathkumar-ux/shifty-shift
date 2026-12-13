FROM node:24-bookworm-slim AS ui
WORKDIR /app/mobile
COPY mobile/package*.json ./
RUN npm ci
COPY mobile/ ./
RUN npm run build
WORKDIR /app
COPY package*.json ./
RUN npm ci --ignore-scripts

FROM python:3.11-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home shield
COPY --from=ui /usr/local/bin/node /usr/local/bin/node
COPY --from=ui /app/mobile/dist mobile/dist
COPY --from=ui /app/node_modules node_modules
COPY backend backend
USER shield
EXPOSE 8000
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000"]
