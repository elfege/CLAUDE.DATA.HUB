#!/usr/bin/env bash
# ╔═══════════════════════════════════════════════════════════════════════╗
# ║  Claude Data Hub — start.sh                                         ║
# ║  Pulls secrets, configures env, starts Docker Compose stack         ║
# ╚═══════════════════════════════════════════════════════════════════════╝

set -euo pipefail

# ── Script location ───────────────────────────────────────────────────────────
SCRIPT_NAME="$(basename "${BASH_SOURCE[0]}")"
SCRIPT_R_PATH=$(realpath "${BASH_SOURCE[0]}")
SCRIPT_DIR="${SCRIPT_R_PATH%${SCRIPT_NAME}}"
cd "$SCRIPT_DIR" &>/dev/null || true

# ── Source utilities ──────────────────────────────────────────────────────────
. ~/.env.colors 2>/dev/null || true
. ~/logger.sh --no-exec &>/dev/null || true
. ~/.bash_utils --no-exec &>/dev/null || {
    echo -e "${RED:-}ERROR: Failed to source ~/.bash_utils — cannot continue${NC:-}"
    exit 1
}

echo ""
echo -e "${CYAN:-}═══════════════════════════════════════════════════${NC:-}"
echo -e "${CYAN:-}   CLAUDE DATA HUB — Starting...${NC:-}"
echo -e "${CYAN:-}═══════════════════════════════════════════════════${NC:-}"
echo ""

# ── Pull AWS secrets ──────────────────────────────────────────────────────────
echo -e "${YELLOW:-}Pulling secrets from AWS Secrets Manager...${NC:-}"

set -a
pull_aws_secrets ELFEGE-secrets 1
pull_aws_secrets NVR-Secrets 1
set +a

# ── Generate HUB_API_TOKEN if not set ─────────────────────────────────────────
if [[ -z "${HUB_API_TOKEN:-}" ]]; then
    echo -e "${YELLOW:-}HUB_API_TOKEN not set — generating ephemeral token${NC:-}"
    export HUB_API_TOKEN=$(python3 -c "import secrets; print(secrets.token_urlsafe(36))")
    echo -e "${GREEN:-}Token generated (ephemeral — will change on next restart)${NC:-}"
    echo -e "${YELLOW:-}  To persist: push_secret_to_aws 'HUB-Secrets' HUB_API_TOKEN '${HUB_API_TOKEN}' 1${NC:-}"
else
    echo -e "${GREEN:-}HUB_API_TOKEN loaded from AWS${NC:-}"
fi

# ── Validate critical env vars ────────────────────────────────────────────────
missing=()
[[ -z "${ANTHROPIC_API_KEY:-}" ]] && missing+=("ANTHROPIC_API_KEY")

if [[ ${#missing[@]} -gt 0 ]]; then
    echo -e "${YELLOW:-}WARNING: Missing optional secrets: ${missing[*]}${NC:-}"
    echo -e "${YELLOW:-}  Some features may be unavailable.${NC:-}"
fi

# ── Export for docker-compose ─────────────────────────────────────────────────
export POSTGRES_USER="${POSTGRES_USER:-hub}"
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-hub_dev_password}"
export POSTGRES_DB="${POSTGRES_DB:-claude_hub}"

# ── Show config summary ──────────────────────────────────────────────────────
echo ""
echo -e "${BLUE:-}Configuration:${NC:-}"
echo -e "  FastAPI:    http://$(hostname -I | awk '{print $1}'):8200"
echo -e "  PostgreSQL: localhost:5436"
echo -e "  MQTT:       localhost:1885"
echo -e "  Auth:       ${HUB_API_TOKEN:+enabled (Bearer token)}${HUB_API_TOKEN:-disabled (dev mode)}"
echo ""

# ── Start Docker Compose ─────────────────────────────────────────────────────
echo -e "${CYAN:-}Starting Docker Compose stack...${NC:-}"
docker compose up -d

# ── Wait for health ───────────────────────────────────────────────────────────
echo -e "${YELLOW:-}Waiting for services...${NC:-}"
HOST_IP=$(hostname -I | awk '{print $1}')

for i in $(seq 1 30); do
    if curl -sf "http://localhost:8200/health" >/dev/null 2>&1; then
        echo ""
        echo -e "${GREEN:-}═══════════════════════════════════════════════════${NC:-}"
        echo -e "${GREEN:-}   Claude Data Hub is LIVE${NC:-}"
        echo -e "${GREEN:-}   Dashboard: http://${HOST_IP}:8200${NC:-}"
        echo -e "${GREEN:-}   API Docs:  http://${HOST_IP}:8200/docs${NC:-}"
        echo -e "${GREEN:-}   MQTT:      ${HOST_IP}:1885${NC:-}"
        echo -e "${GREEN:-}═══════════════════════════════════════════════════${NC:-}"
        echo ""
        exit 0
    fi
    sleep 1
    printf "."
done

echo ""
echo -e "${RED:-}WARNING: Health check timed out after 30s${NC:-}"
echo -e "${YELLOW:-}Check logs: docker compose logs hub-app${NC:-}"
exit 1
