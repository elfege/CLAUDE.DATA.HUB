#!/usr/bin/env bash
# ╔═══════════════════════════════════════════════════════════════════════╗
# ║  Claude Data Hub — deploy.sh                                        ║
# ║  Full rebuild: down → clean → build → start                         ║
# ╚═══════════════════════════════════════════════════════════════════════╝

set -euo pipefail

SCRIPT_NAME="$(basename "${BASH_SOURCE[0]}")"
SCRIPT_R_PATH=$(realpath "${BASH_SOURCE[0]}")
SCRIPT_DIR="${SCRIPT_R_PATH%${SCRIPT_NAME}}"
cd "$SCRIPT_DIR" &>/dev/null || true

. ~/.env.colors 2>/dev/null || true

# ── Parse arguments ───────────────────────────────────────────────────────────
do_prune=false
do_nocache=false
for arg in "$@"; do
    case $arg in
    --prune) do_prune=true ;;
    --no-cache) do_nocache=true ;;
    esac
done

echo ""
echo -e "${CYAN:-}═══════════════════════════════════════════════════${NC:-}"
echo -e "${CYAN:-}   CLAUDE DATA HUB — Deploy${NC:-}"
echo -e "${CYAN:-}═══════════════════════════════════════════════════${NC:-}"
echo ""

# ── Stop existing ─────────────────────────────────────────────────────────────
echo -e "${YELLOW:-}Stopping existing containers...${NC:-}"
docker compose down --remove-orphans 2>/dev/null || true

# ── Prune ─────────────────────────────────────────────────────────────────────
if ! $do_prune; then
    read -t 3 -p "Prune Docker volumes/cache? (yes/no, 3s timeout): " prune_answer || true
    echo ""
    [[ "${prune_answer:-}" == "yes" || "${prune_answer:-}" == "YES" ]] && do_prune=true
fi

if $do_prune; then
    echo -e "${YELLOW:-}Pruning Docker volumes and build cache...${NC:-}"
    docker volume prune -f 2>/dev/null || true
    docker builder prune -af 2>/dev/null || true
fi

# ── Build ─────────────────────────────────────────────────────────────────────
echo -e "${CYAN:-}Building images...${NC:-}"
if $do_nocache; then
    docker compose build --no-cache
else
    docker compose build
fi

# ── Start ─────────────────────────────────────────────────────────────────────
echo -e "${CYAN:-}Handing off to start.sh...${NC:-}"
source ./start.sh
