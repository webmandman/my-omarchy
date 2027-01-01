#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")"
case "${1:---preview}" in
  --preview|--dry-run) action=preview ;;
  --apply) action=apply ;;
  --rollback) exec bin/my-omarchy rollback ;;
  *) echo "Usage: $0 [--preview|--apply|--rollback]" >&2; exit 2 ;;
esac
bin/my-omarchy validate
exec bin/my-omarchy "$action"
