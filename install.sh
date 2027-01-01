#!/usr/bin/env bash
# Run from a trusted checkout. The preview performs no downloads or installations.
set -euo pipefail
cd -- "$(dirname -- "$(realpath -- "$0")")"
case "${1:---preview}" in
  --preview|--dry-run) mode=preview ;;
  --apply) mode=apply ;;
  --stage) mode=stage ;;
  *) echo "Usage: $0 [--preview|--apply|--stage] [local component directory]" >&2; exit 2 ;;
esac
for cmd in python3 bash git cmake c++ ctest; do
  command -v "$cmd" >/dev/null || { echo "Missing prerequisite: $cmd" >&2; exit 1; }
done
./restore.sh --preview
python3 scripts/components.py "$mode" "${2:-}"
if [[ $mode == apply ]]; then
  echo "Core installation finished. Private synchronization requires one-time authorization."
fi
