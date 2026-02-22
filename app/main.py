import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Depends, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

import config
from database import get_session, async_session, Message, Event
from mqtt_client import mqtt_lifespan, publish_new_message, publish_user_broadcast
from schemas import UserBroadcast, MessageOut

from routes.messages import router as messages_router
from routes.instances import router as instances_router
from routes.knowledge import router as knowledge_router
from routes.projects import router as projects_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("hub")

# ── WebSocket connection manager ──────────────────────────────────────────────

class ConnectionManager:
    """Manages WebSocket connections for real-time UI updates."""

    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)
        logger.info("WebSocket client connected (%d total)", len(self.active))

    def disconnect(self, ws: WebSocket):
        self.active.remove(ws)
        logger.info("WebSocket client disconnected (%d total)", len(self.active))

    async def broadcast(self, event_type: str, data: dict):
        """Broadcast an event to all connected WebSocket clients."""
        payload = json.dumps({"type": event_type, "data": data, "ts": datetime.now(timezone.utc).isoformat()})
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.remove(ws)


ws_manager = ConnectionManager()


# ── App lifecycle ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start MQTT connection and background tasks."""
    logger.info("Claude Data Hub starting...")

    if not config.HUB_API_TOKEN:
        logger.warning("HUB_API_TOKEN not set — running in dev mode (no auth)")

    async with mqtt_lifespan():
        # Start PG LISTEN for real-time push to WebSocket clients
        pg_task = asyncio.create_task(pg_listen_loop())
        yield
        pg_task.cancel()
        try:
            await pg_task
        except asyncio.CancelledError:
            pass

    logger.info("Claude Data Hub stopped")


async def pg_listen_loop():
    """Listen to PostgreSQL NOTIFY channels and push to WebSocket clients."""
    import asyncpg

    # Extract raw connection params from SQLAlchemy URL
    url = config.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
    try:
        conn = await asyncpg.connect(url)

        def on_new_message(conn, pid, channel, payload):
            data = json.loads(payload)
            asyncio.create_task(ws_manager.broadcast("new_message", data))

        def on_status_change(conn, pid, channel, payload):
            data = json.loads(payload)
            asyncio.create_task(ws_manager.broadcast("message_status", data))

        await conn.add_listener("new_message", on_new_message)
        await conn.add_listener("message_status", on_status_change)

        logger.info("PostgreSQL LISTEN active on new_message, message_status")

        # Keep connection alive
        while True:
            await asyncio.sleep(30)
            await conn.execute("SELECT 1")

    except asyncio.CancelledError:
        await conn.close()
    except Exception as e:
        logger.error("PG LISTEN loop failed: %s", e)


# ── App setup ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Claude Data Hub",
    description="Centralized communication and knowledge hub for Claude Code instances",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


# ── Auth middleware ────────────────────────────────────────────────────────────

PUBLIC_PATHS = {"/", "/health", "/docs", "/openapi.json", "/redoc", "/ws", "/favicon.ico"}
PUBLIC_PREFIXES = ("/static/",)


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    """Bearer token authentication — same pattern as dDMSC/NVR/TILES."""
    if not config.HUB_API_TOKEN:
        return await call_next(request)  # Dev mode: no auth

    path = request.url.path

    # Whitelist public paths
    if path in PUBLIC_PATHS or any(path.startswith(p) for p in PUBLIC_PREFIXES):
        return await call_next(request)

    # Check Bearer token
    auth_header = request.headers.get("Authorization", "")
    if auth_header == f"Bearer {config.HUB_API_TOKEN}":
        return await call_next(request)

    # Check query param fallback (for browser convenience)
    token_param = request.query_params.get("token", "")
    if token_param == config.HUB_API_TOKEN:
        return await call_next(request)

    raise HTTPException(status_code=401, detail="Unauthorized — provide Bearer token")


# ── Include routers ───────────────────────────────────────────────────────────

app.include_router(messages_router)
app.include_router(instances_router)
app.include_router(knowledge_router)
app.include_router(projects_router)


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "service": "claude-data-hub", "version": "1.0.0"}


# ── Dashboard UI ──────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


# ── User broadcast endpoint (from UI) ────────────────────────────────────────

@app.post("/api/user/broadcast", response_model=MessageOut)
async def user_broadcast(broadcast: UserBroadcast, db: AsyncSession = Depends(get_session)):
    """Send a message from Elfege (the user) to agents via the UI."""
    new_msg = Message(
        from_instance="user",
        to_instance=broadcast.to_instance,
        subject=broadcast.subject,
        body=broadcast.body,
        priority=broadcast.priority,
        status="PENDING",
    )
    db.add(new_msg)
    await db.commit()
    await db.refresh(new_msg)

    # Audit
    db.add(Event(event_type="user_broadcast", actor="user",
                 details={"message_id": new_msg.id, "to": broadcast.to_instance, "subject": broadcast.subject}))
    await db.commit()

    # MQTT
    out = MessageOut.model_validate(new_msg).model_dump(mode="json")
    await publish_user_broadcast(out)
    await publish_new_message(out)

    return new_msg


# ── WebSocket ─────────────────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Clients can send ping/pong or commands
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
