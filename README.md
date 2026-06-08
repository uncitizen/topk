# QuickBooks Commerce - Top Sales by Category

A full Lambda Architecture demo for predicting and analyzing top-selling products by category. Built for a system design interview presentation.

## Architecture

High-level functional diagram (no tools, no UI): [docs/architecture.md](docs/architecture.md) · [diagram](docs/architecture-diagram.png)

Concrete implementation diagram (same layout, named services): [data-processing-diagram.png](docs/data-processing-diagram.png)

```
Producer -> Kafka -> Flink (speed layer) -> PostgreSQL
                                              |
                         Batch Aggregator (batch layer) -> merged_rollups -> Redis
                                              |
                         FastAPI Backend <- React Frontend
```

ML training and production lifecycle (diagram + talk track): [docs/ml-pipeline.md](docs/ml-pipeline.md) · [diagram](docs/ml-pipeline-diagram.png).

**14 services** running via Docker Compose:

| Service | Port | Description |
|---------|------|-------------|
| Frontend | [localhost:5173](http://localhost:5173) | React dashboard with charts, event injector, message tracker |
| Backend API | [localhost:8000](http://localhost:8000/docs) | FastAPI with auto-generated docs |
| Kafka UI | [localhost:8080](http://localhost:8080) | Kafka topic browser and consumer monitoring |
| Flink UI | [localhost:8081](http://localhost:8081) | Streaming job monitoring |
| Grafana | [localhost:3000](http://localhost:3000) | Pipeline metrics dashboard (admin/admin) |
| Prometheus | [localhost:9090](http://localhost:9090) | Metrics scraping |

## Quick Start

```bash
docker compose up -d
```

Wait ~90 seconds for backfill to complete, then open [localhost:5173](http://localhost:5173).

`flink-sql-init` is a one-shot container: it submits the Flink SQL pipeline and **exits with code 0**. That is expected. The long-running Flink cluster is `flink-jobmanager` and `flink-taskmanager` (Flink UI on port 8081). To resubmit jobs after a Flink restart:

```bash
docker compose up flink-sql-init --force-recreate
```

To tear down:
```bash
docker compose down -v
```

## Data Flow

1. **Producer** generates 2 years of historical sales data (backfill) then switches to live mode (~1 event/sec)
2. **Kafka** receives events on `sales-events` topic
3. **Flink SQL** (speed layer) consumes from Kafka, writes raw events to PostgreSQL `sales` table, and computes hourly `stream_rollups`
4. **Batch Aggregator** (batch layer) runs every 60s, computes accurate rollups from raw data, reconciles with stream rollups into `merged_rollups`, and publishes top-K to Redis
5. **Backend API** reads from `merged_rollups` (with Redis cache) and serves the React frontend
6. **Frontend** displays top sales charts, product drill-down, trend lines, ML forecasts, event injection, and message tracing

## Key Features

- **Lambda Architecture**: Speed layer (Flink) for low-latency + batch layer for accuracy
- **ML Forecasting**: Facebook Prophet for time-series prediction per category
- **Event Tracing**: Inject custom events and track them through the pipeline
- **Full Observability**: Prometheus + Grafana dashboards, Kafka UI, Flink UI
- **Selectable Time Periods**: Week, Month, Quarter, Year views

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/categories` | List all categories |
| GET | `/api/top-sales?period=month` | Top sales by category |
| GET | `/api/top-products?category=Electronics&period=month` | Top products within category |
| GET | `/api/trends?category=Electronics&period=month` | Historical trend data |
| GET | `/api/forecast?period=month` | ML forecasts per category |
| GET | `/api/summary?period=month` | Summary statistics |
| POST | `/api/ingest` | Inject a custom sale event |
| GET | `/api/trace/{trace_id}` | Track event through pipeline |

## Tech Stack

- **Frontend**: React, TypeScript, Tailwind CSS, Recharts
- **Backend**: Python, FastAPI, SQLAlchemy, Prophet
- **Stream Processing**: Apache Flink SQL
- **Message Queue**: Apache Kafka
- **Database**: PostgreSQL
- **Cache**: Redis
- **Monitoring**: Prometheus, Grafana, Kafka UI
- **Container Orchestration**: Docker Compose
