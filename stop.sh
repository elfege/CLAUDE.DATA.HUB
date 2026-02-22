#!/usr/bin/env bash
# ╔═══════════════════════════════════════════════════════════════════════╗
# ║  Claude Data Hub — stop.sh                                          ║
# ╚═══════════════════════════════════════════════════════════════════════╝

SCRIPT_NAME="$(basename "${BASH_SOURCE[0]}")"
SCRIPT_R_PATH=$(realpath "${BASH_SOURCE[0]}")
SCRIPT_DIR="${SCRIPT_R_PATH%${SCRIPT_NAME}}"
cd "$SCRIPT_DIR" &>/dev/null || true

. ~/.env.colors 2>/dev/null || true

echo -e "${CYAN:-}Stopping Claude Data Hub...${NC:-}"
docker compose down
echo -e "${GREEN:-}Stopped.${NC:-}"
