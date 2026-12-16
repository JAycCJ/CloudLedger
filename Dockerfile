FROM node:24-slim AS web
WORKDIR /build
COPY ui/package*.json ./
RUN npm ci
COPY ui/public ./public
COPY ui/index.html ui/main.jsx ui/style.css ui/aws-results.json ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir data && chown 10001 data
COPY *.py benchmark.json ./
COPY --from=web /build/dist ui/dist
ENV HOME=/app/data
USER 10001
CMD ["gunicorn","-b","0.0.0.0:8080","--threads","4","app:app"]
