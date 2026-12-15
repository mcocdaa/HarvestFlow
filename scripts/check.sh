#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT/backend"
echo "==> [HarvestFlow] Backend ruff check..."
uv run --frozen ruff check . ../plugins
echo "==> [HarvestFlow] Backend pytest..."
uv run --frozen pytest -q

cd "$PROJECT_ROOT/frontend"
echo "==> [HarvestFlow] Frontend lint & test..."
npm run lint
npm test -- --run

echo "✓ 全部检查通过 (HarvestFlow)"
