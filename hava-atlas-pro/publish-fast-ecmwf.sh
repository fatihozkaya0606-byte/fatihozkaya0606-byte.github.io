#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 2
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
deadline=$((SECONDS+1950))
batch=2
while (( SECONDS + 150 < deadline )); do
  git fetch --depth=1 origin main
  git reset --hard FETCH_HEAD
  git clean -f -- 'hava-atlas-pro/raw/ecmwf-fast-*.json' 'hava-atlas-pro/raw/ecmwf-fast-*.tmp'
  code=0
  remaining=$((deadline-SECONDS))
  timeout "$((remaining<540?remaining:540))" python hava-atlas-pro/fast-ecmwf.py --batch "$batch" || code=$?
  git add -A -- 'hava-atlas-pro/raw/ecmwf-fast-*.json'
  if git diff --cached --quiet; then
    (( code == 0 )) && exit 0
    exit "$code"
  fi
  git commit -m 'Publish verified Open-Meteo ECMWF HRES surface leads'
  pushed=false
  for attempt in 1 2 3 4 5; do
    if git push origin HEAD:main; then pushed=true;break;fi
    git fetch --depth=1 origin main || continue
    git rebase --onto FETCH_HEAD HEAD^ || { git rebase --abort || true; break; }
    sleep 2
  done
  $pushed || exit 1
  batch=6
  (( code == 0 )) || exit "$code"
done
