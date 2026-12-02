#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

usage() {
  cat <<'EOF'
Usage: ./manage.sh <command>

  check       Run the site contract tests
  dev start   Serve the site at http://localhost:8003
  dev stop    Stop the server on port 8003
EOF
}

case "${1:-}" in
  check)
    exec ./test.sh
    ;;
  dev)
    case "${2:-}" in
      start)
        exec ./scripts/test_local.sh
        ;;
      stop)
        if pkill -f "python.*http.server.*8003"; then
          echo "Development server stopped"
        else
          echo "No development server running on port 8003"
        fi
        ;;
      *)
        usage
        exit 1
        ;;
    esac
    ;;
  ""|help|-h|--help)
    usage
    ;;
  *)
    usage
    exit 1
    ;;
esac
