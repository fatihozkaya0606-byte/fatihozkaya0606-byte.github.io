#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 2
mode="$1"; folder=raw
case "$mode" in
  gfs) prefix=gfs-long; command=(python hava-atlas-pro/build-long-gfs.py);;
  ecmwf) prefix=ecmwf-early-long; command=(python hava-atlas-pro/build-long-hd.py ecmwf europe);;
  icon) prefix=icon-long; command=(python hava-atlas-pro/build-long-icon.py icon);;
  world-gfs|world-ecmwf|world-icon) folder=world; prefix="${mode#world-}"; command=(python hava-atlas-pro/build-world.py "$prefix");;
  *) exit 2;;
esac
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
limit=$((SECONDS+26*60))
failures=0
batch_timeout=240
[[ "$mode" == "icon" || "$mode" == "world-icon" ]] && batch_timeout=540
for attempt in $(seq 1 24); do
  if (( SECONDS >= limit )); then break; fi
  # Isolated checkout: regenerate against the newest published data on a competing push.
  if ! git fetch --depth=1 origin main; then
    failures=$((failures+1)); if (( failures>=5 )); then exit 1; fi
    sleep 5; continue
  fi
  git reset --hard FETCH_HEAD
  code=0
  timeout "$batch_timeout" "${command[@]}" || code=$?
  if (( code != 0 )); then
    if (( code == 124 )); then echo "$mode processing timed out; last verified data is still served"; else echo "$mode produced no update (exit $code); last verified data is still served"; fi
    if [[ "$mode" == "gfs" ]]; then sleep 35; continue; fi
    exit 0
  fi
  spec="hava-atlas-pro/$folder/$prefix-*.json"
  if [[ -n "$(git status --porcelain -- "$spec")" ]]; then git add -A -- "$spec"; fi
  if git diff --cached --quiet; then
    if [[ "$mode" != "gfs" ]]; then break; fi
    if python -c 'import json; s=set(json.load(open("hava-atlas-pro/raw/gfs-long-meta.json"))["steps"]); raise SystemExit(0 if (set(range(3,241,3)) | set(range(246,385,6))) <= s else 1)'; then break; fi
    sleep 40; continue
  fi
  git commit -m "Publish verified $mode forecast leads"
  if git push origin HEAD:refs/heads/main; then
    failures=0
  else
    failures=$((failures+1))
    echo "Main advanced or was temporarily unavailable; rebuilding from saved data"
    if (( failures>=5 )); then exit 1; fi
    sleep 5
  fi
done
