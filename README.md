# 智能医疗数据处理系统 (Smart Medical Data Processing System)

## Architecture Overview

The system follows a **3-layer edge-cloud architecture**:

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend Layer                           │
│                    Dashboard (port 8080)                        │
└───────────────────────────┬─────────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────────┐
│                     Cloud Service Layer                         │
│  ┌──────────┐ ┌─────────────┐ ┌──────────────┐ ┌────────────┐  │
│  │ API GW   │ │ User Svc    │ │ Device Svc   │ │ Data Ingest│  │
│  │ :5000    │ │ :5001       │ │ :5002        │ │ :5003      │  │
│  └──────────┘ └─────────────┘ └──────────────┘ └────────────┘  │
│  ┌──────────────┐ ┌────────────┐ ┌────────────────┐ ┌────────┐ │
│  │ Analysis Svc │ │ Report Svc │ │ Notification   │ │ ML     │ │
│  │ :5004        │ │ :5005      │ │ :5006          │ │ :5007  │ │
│  └──────────────┘ └────────────┘ └────────────────┘ └────────┘ │
│                                                                 │
│  ┌──────────┐ ┌─────┐ ┌──────────┐ ┌───────┐ ┌────┐ ┌───────┐ │
│  │ Postgres │ │Redis│ │ TDengine │ │ Kafka │ │ ES │ │ MinIO │ │
│  │ :5432    │ │:6379│ │ :6030    │ │ :9092 │ │9200│ │9000   │ │
│  └──────────┘ └─────┘ └──────────┘ └───────┘ └────┘ └───────┘ │
└─────────────────────────────────────────────────────────────────┘
                            │
┌───────────────────────────▼─────────────────────────────────────┐
│                       Edge Layer                                │
│  ┌──────────────┐  ┌─────────────────┐  ┌────────────────────┐  │
│  │ Edge Gateway │  │ Device Simulator│  │ MQTT Broker        │  │
│  │              │  │                 │  │ (Mosquitto :1883)  │  │
│  └──────────────┘  └─────────────────┘  └────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

- **Edge Layer** — IoT devices and simulators push vitals data via MQTT through the edge gateway to the cloud.
- **Cloud Service Layer** — Microservices (API Gateway, User, Device, Data Ingest, Analysis, Report, Notification, ML Inference) backed by Kafka (messaging), PostgreSQL (relational), TDengine (time-series), Redis (cache), Elasticsearch (search), and MinIO (object storage).
- **Frontend Layer** — A web dashboard for real-time monitoring, analytics, and device management.

## Quick Start

```bash
cd deploy/docker-compose
docker-compose up -d
```

To stop all services:

```bash
docker-compose down
```

To rebuild services after code changes:

```bash
docker-compose up -d --build
```

## Service Endpoints

| Service             | Container          | Port  | Description                        |
|---------------------|--------------------|-------|------------------------------------|
| API Gateway         | api-gateway        | 5000  | Unified API entry point            |
| User Service        | user-service       | 5001  | Authentication & user management   |
| Device Service      | device-service     | 5002  | Device registration & management   |
| Data Ingest         | data-ingest        | 5003  | Real-time data ingestion pipeline  |
| Analysis Service    | analysis-service   | 5004  | Data analysis & query engine       |
| Report Service      | report-service     | 5005  | Report generation & export         |
| Notification Service| notification-service| 5006 | Alerting & notifications          |
| ML Inference        | ml-inference       | 5007  | Machine learning model serving     |
| Frontend Dashboard  | frontend           | 8080  | Web UI                             |
| MQTT Broker         | mosquitto          | 1883  | IoT message broker                 |
| Kafka               | kafka             | 9092  | Event streaming (KRaft mode)       |
| PostgreSQL          | postgres          | 5432  | Relational database                |
| Redis               | redis             | 6379  | Cache & session store              |
| TDengine            | tdengine          | 6030  | Time-series database               |
| Elasticsearch       | elasticsearch     | 9200  | Full-text search & log analytics   |
| MinIO               | minio             | 9000  | Object storage (S3-compatible)     |
| MinIO Console       | minio             | 9001  | MinIO web management UI            |

## Project Structure

```
medical-iot-system/
├── README.md
├── deploy/
│   └── docker-compose/
│       ├── docker-compose.yml       # Service orchestration
│       ├── .env                     # Environment variables
│       └── mosquitto/
│           └── config/
│               └── mosquitto.conf   # MQTT broker configuration
├── cloud-services/
│   ├── api-gateway/                 # API Gateway service
│   ├── user-service/                # User management
│   ├── device-service/              # Device management
│   ├── data-ingest/                 # Data ingestion pipeline
│   ├── analysis-service/            # Data analysis
│   ├── report-service/              # Report generation
│   ├── notification-service/        # Notifications & alerts
│   └── ml-inference/                # ML model inference
├── edge-gateway/                    # Edge gateway node
├── device-simulator/                # Simulated IoT devices
└── frontend-dashboard/              # Web dashboard UI
```

## Configuration

All service connections are configured via environment variables in `deploy/docker-compose/.env`. Key variables:

- `KAFKA_BOOTSTRAP_SERVERS` — Kafka broker address
- `POSTGRES_*` — PostgreSQL connection parameters
- `REDIS_HOST` / `REDIS_PORT` — Redis connection
- `TDENGINE_*` — TDengine time-series DB connection
- `MQTT_BROKER` / `MQTT_PORT` — MQTT broker address
- `ELASTICSEARCH_*` — Elasticsearch connection
- `MINIO_*` — MinIO object storage credentials
- `JWT_SECRET_KEY` — JWT signing secret

## License

Internal use only.
