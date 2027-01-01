#!/usr/bin/env bash
# Inspect this file first. Supply the owner and a separately verified full Git revision.
set -euo pipefail
owner=${1:?Expected GitHub owner}
revision=${2:?Expected 40-character revision}
[[ $owner =~ ^[a-zA-Z0-9_-]+$ && $revision =~ ^[0-9a-f]{40}$ ]] || exit 2
destination=$HOME/Work/my-omarchy
origin="https://github.com/$owner/my-omarchy.git"
if [[ ! -e $destination ]]; then
  git clone --no-checkout "$origin" "$destination"
  git -C "$destination" checkout --detach "$revision"
  git -C "$destination" switch -c personal-restore
fi
cd "$destination"
[[ $(git config --get remote.origin.url) == "$origin" && $(git rev-parse HEAD) == "$revision" ]] || {
  echo 'Existing checkout differs. Inspect it before continuing.' >&2; exit 1;
}
[[ -z $(git status --porcelain) ]] || { echo 'Use a clean checkout.' >&2; exit 1; }
case "${3:---apply}" in
  --apply|--stage|--preview) exec ./install.sh "${3:---apply}" ;;
  *) exit 2 ;;
esac
