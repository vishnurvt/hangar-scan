FROM node:22-slim AS viewer
WORKDIR /app
COPY package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --from=viewer /app/node_modules ./node_modules
COPY *.py sensor.json Hangar_model.stl b787_10.stl ./
COPY examples ./examples
COPY docs/aircraft.png ./docs/aircraft.png
COPY web ./web
CMD ["sh", "-c", "exec python -m uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}"]
