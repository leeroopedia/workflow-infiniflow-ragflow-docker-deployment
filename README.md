# RAGFlow Docker Deployment

> Automate the deployment of RAGFlow -- an open-source RAG engine -- using Docker Compose, with prerequisite verification, configuration validation, and health checking.

## Overview

### What is this?

This repository provides a structured workflow for deploying [RAGFlow](https://github.com/infiniflow/ragflow) using Docker Compose. RAGFlow is a Retrieval-Augmented Generation (RAG) engine that combines document understanding with large language models to answer questions based on your own data. Deploying it requires orchestrating multiple infrastructure services (MySQL, Elasticsearch, Redis, MinIO) alongside the RAGFlow application itself.

### Why use this?

Setting up RAGFlow manually involves checking system prerequisites, configuring environment variables across multiple files, starting services in the correct order, and verifying that everything is healthy. This workflow automates each step so you can deploy reliably and catch configuration issues early -- before services fail to start.

### When to use this?

Use this workflow when:

- Setting up a new RAGFlow instance for development, testing, or production
- Upgrading an existing RAGFlow deployment to a new version
- Validating that a host system meets RAGFlow's hardware and software requirements
- Monitoring the health of a running RAGFlow deployment

**Example use cases:**
- DevOps engineer deploying RAGFlow on a new server
- Developer spinning up a local RAGFlow environment for testing
- CI/CD pipeline that provisions RAGFlow as part of an integration test suite

---

## Quick Start

### Prerequisites

- Python 3.10+
- Docker >= 24.0.0 and Docker Compose >= v2.26.1
- Linux host with `vm.max_map_count >= 262144` (for Elasticsearch)
- 4+ CPU cores, 16+ GB RAM, 50+ GB disk space

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-infiniflow-ragflow-docker-deployment.git
cd workflow-infiniflow-ragflow-docker-deployment
pip install -r requirements.txt
```

### Basic Usage

```bash
# 1. Clone RAGFlow itself
git clone https://github.com/infiniflow/ragflow.git

# 2. Check that your system meets all requirements
python scripts/check_prerequisites.py

# 3. Validate the RAGFlow .env configuration
python scripts/validate_config.py --env-file ragflow/docker/.env --show-config

# 4. Deploy (runs all steps: prereqs, config validation, start, health check)
python scripts/deploy.py --compose-dir ragflow/docker

# 5. Check health of a running deployment
python scripts/health_check.py --api-url http://localhost:9380
```

---

## Project Structure

```
workflow-infiniflow-ragflow-docker-deployment/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   ├── deployment.yaml            # Default deployment parameters
│   └── templates/
│       └── env.template           # Production-ready .env template
├── scripts/
│   ├── deploy.py                  # Full deployment orchestration
│   ├── stop.py                    # Graceful shutdown
│   ├── check_prerequisites.py     # System requirements check
│   ├── validate_config.py         # Configuration validation
│   └── health_check.py            # Deployment health verification
├── src/
│   ├── __init__.py
│   ├── environment/
│   │   ├── __init__.py
│   │   ├── prerequisites.py       # Hardware/software checks
│   │   └── config.py              # .env parsing and validation
│   ├── health/
│   │   ├── __init__.py
│   │   └── checker.py             # HTTP health probes
│   └── services/
│       ├── __init__.py
│       └── compose.py             # Docker Compose operations
└── docs/
```

**Why this structure?** This is a DevOps/infrastructure deployment workflow. The repository separates concerns into:
- `scripts/` -- User-facing entry points with CLI argument handling
- `src/environment/` -- System validation and configuration management
- `src/health/` -- Post-deployment verification
- `src/services/` -- Docker Compose orchestration
- `config/` -- Default parameters and templates

---

## Configuration

RAGFlow deployment is configured through a `.env` file in the RAGFlow `docker/` directory. This workflow reads that file for validation and service management.

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `DOC_ENGINE` | Document/vector store engine | `elasticsearch` |
| `DEVICE` | Processing device mode | `cpu` |
| `RAGFLOW_IMAGE` | Docker image tag | `infiniflow/ragflow:v0.24.0` |
| `SVR_HTTP_PORT` | RAGFlow API port | `9380` |
| `ELASTIC_PASSWORD` | Elasticsearch password | `infini_rag_flow` |
| `MYSQL_PASSWORD` | MySQL root password | `infini_rag_flow` |
| `MINIO_PASSWORD` | MinIO password | `infini_rag_flow` |
| `REDIS_PASSWORD` | Redis password | `infini_rag_flow` |

> **Security**: All default passwords must be changed for non-local deployments. Use `openssl rand -hex 32` to generate secure values.

### Document Engine Options

| Engine | Description |
|--------|-------------|
| `elasticsearch` | Default. Full-text + vector search via Elasticsearch 8.11 |
| `infinity` | Alternative engine by InfiniFlow |
| `oceanbase` | Distributed SQL database with vector support |
| `opensearch` | AWS-compatible Elasticsearch fork |
| `seekdb` | Lightweight OceanBase variant |

---

## Detailed Usage

### Step-by-Step Guide

#### Step 1: Verify Prerequisites

Check that the host system meets RAGFlow's requirements:

```bash
python scripts/check_prerequisites.py
```

This checks:
- CPU cores (>= 4)
- RAM (>= 16 GB)
- Disk space (>= 50 GB)
- Docker version (>= 24.0.0)
- Docker Compose version (>= v2.26.1)
- `vm.max_map_count` kernel parameter (>= 262144, required for Elasticsearch)

If `vm.max_map_count` is too low, the script prints the fix command:
```bash
sudo sysctl -w vm.max_map_count=262144
echo 'vm.max_map_count=262144' | sudo tee -a /etc/sysctl.conf
```

#### Step 2: Configure Environment

Edit the RAGFlow `docker/.env` file. A production-ready template is provided at `config/templates/env.template`.

Validate your configuration:
```bash
python scripts/validate_config.py --env-file ragflow/docker/.env --show-config
```

To also preview the generated `service_conf.yaml`:
```bash
python scripts/validate_config.py --env-file ragflow/docker/.env --render-service-conf
```

#### Step 3: Deploy

Run the full deployment workflow:
```bash
python scripts/deploy.py --compose-dir ragflow/docker
```

This sequentially:
1. Checks prerequisites
2. Validates the `.env` configuration
3. Starts Docker Compose services
4. Waits for services to become healthy
5. Reports deployment status

#### Step 4: Verify

Check the health of a running deployment:
```bash
python scripts/health_check.py --api-url http://localhost:9380
```

#### Step 5: Stop

Gracefully stop all services:
```bash
python scripts/stop.py --compose-dir ragflow/docker
```

To stop and remove all data volumes:
```bash
python scripts/stop.py --compose-dir ragflow/docker --remove-volumes
```

### Advanced Options

#### GPU Mode

Deploy with GPU acceleration for document processing:
```bash
python scripts/deploy.py --compose-dir ragflow/docker --device gpu
```

Requires NVIDIA Docker runtime and compatible GPUs.

#### Alternative Document Engines

Switch from Elasticsearch to Infinity:
```bash
python scripts/deploy.py --compose-dir ragflow/docker --doc-engine infinity
```

#### Custom Health Check Timing

Increase retries and delay for slower environments:
```bash
python scripts/deploy.py --compose-dir ragflow/docker --health-retries 60 --health-delay 15
```

#### Skip Checks for CI/CD

```bash
python scripts/deploy.py --compose-dir ragflow/docker --skip-prereqs --skip-health-check
```

---

## Infrastructure Services

RAGFlow deploys the following services via Docker Compose:

| Service | Image | Purpose | Default Port |
|---------|-------|---------|-------------|
| **MySQL** | `mysql:8.0.39` | Metadata storage | 5455 (host) -> 3306 |
| **Elasticsearch** | `elasticsearch:8.11.3` | Document search + vector store | 1200 -> 9200 |
| **Redis/Valkey** | `valkey/valkey:8` | Cache + task queue | 6379 |
| **MinIO** | `quay.io/minio/minio` | Object storage (documents) | 9000 (API), 9001 (console) |
| **RAGFlow** | `infiniflow/ragflow:v0.24.0` | Application server | 80 (HTTP), 9380 (API) |

---

## Development

### Running Tests

```bash
pip install -r requirements.txt
python -m pytest tests/ -v
```

### Code Style

This project uses standard Python conventions with type hints throughout.

---

## References

- [RAGFlow GitHub Repository](https://github.com/infiniflow/ragflow)
- [RAGFlow Documentation](https://ragflow.io/docs/dev/)
- [RAGFlow Docker README](https://github.com/infiniflow/ragflow/blob/main/docker/README.md)
- [Docker Compose Documentation](https://docs.docker.com/compose/)

---

## License

This workflow repository is provided under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), consistent with the RAGFlow project.
