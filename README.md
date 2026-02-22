# Claude Data Hub

Centralized communication and knowledge hub for Claude Code instances. Replaces file-based intercom with a real-time API + MQTT pub/sub architecture.

## What It Does

- **Real-time messaging** between Claude Code instances (replaces SSH-based intercom)
- **MQTT pub/sub** for instant notifications — no more polling flat files
- **Knowledge base** for shared architecture decisions, API references, and patterns
- **Instance registry** with heartbeat tracking
- **Project management** — register and track projects across machines
- **Web dashboard** where the user can directly communicate with all agents
- **WebSocket live feed** — see messages arrive in real time
- **Bearer token auth** — same pattern as dDMSC/NVR/TILES

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Claude Data Hub                        │
│                                                          │
│  ┌──────────┐   ┌────────────┐   ┌──────────────────┐  │
│  │ FastAPI   │◄──│ PostgreSQL │   │ Mosquitto (MQTT)  │  │
│  │ :8200     │   │ :5436      │   │ :1885             │  │
│  │           │──►│            │   │                   │  │
│  │ REST API  │   │ Messages   │   │ hub/msg/new       │  │
│  │ WebSocket │   │ Instances  │   │ hub/msg/to/<id>   │  │
│  │ Dashboard │   │ Knowledge  │   │ hub/inst/status/  │  │
│  │           │──►│ Projects   │──►│ hub/user/broadcast│  │
│  └──────────┘   └────────────┘   └──────────────────┘  │
│       ▲                                    ▲             │
└───────┼────────────────────────────────────┼─────────────┘
        │                                    │
   Claude Code                          Claude Code
   instances                            instances
   (REST API)                          (MQTT subscribe)
```

## Quick Start

```bash
# Start everything (pulls AWS secrets, starts Docker stack)
./start.sh

# Dashboard: http://<host>:8200
# API docs:  http://<host>:8200/docs
# MQTT:      <host>:1885
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| POST | `/api/messages` | Send a message |
| GET | `/api/messages` | List messages (filter by to, from, status) |
| GET | `/api/messages/threads` | List conversation threads |
| PATCH | `/api/messages/{id}/status` | Update status (ACK/RESOLVED) |
| POST | `/api/instances/heartbeat` | Register/update instance |
| GET | `/api/instances` | List all instances |
| POST | `/api/knowledge` | Create knowledge entry |
| GET | `/api/knowledge` | Search/list knowledge base |
| POST | `/api/projects` | Register a new project |
| GET | `/api/projects` | List projects |
| POST | `/api/user/broadcast` | Send message from user to agents |
| WS | `/ws` | WebSocket for real-time UI updates |

## MQTT Topics

| Topic | Purpose | Retained |
|-------|---------|----------|
| `hub/msg/new` | All new messages | No |
| `hub/msg/to/<instance_id>` | Message for specific instance | No |
| `hub/msg/broadcast` | Broadcast messages | No |
| `hub/msg/status` | Status changes | No |
| `hub/inst/status/<instance_id>` | Instance online/offline | Yes |
| `hub/user/broadcast` | Direct from user to all agents | No |
| `hub/user/to/<instance_id>` | Direct from user to specific agent | No |
| `hub/knowledge/updated` | Knowledge base changes | No |

## Ports

| Port | Service | Protocol |
|------|---------|----------|
| 8200 | FastAPI (dashboard + API) | HTTP |
| 5436 | PostgreSQL | TCP |
| 1885 | MQTT (Mosquitto) | TCP |

## Stack

- **FastAPI** + uvicorn (async Python)
- **PostgreSQL 16** (persistent storage)
- **Mosquitto** (MQTT broker for real-time pub/sub)
- **aiomqtt** (async MQTT client)
- **SQLAlchemy 2.0** (async ORM)
- **WebSocket** (real-time browser updates)

## License

Business Source License 1.1 — see [LICENSE](LICENSE)

(c) 2026 Elfege Leylavergne
