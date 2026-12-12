#!/usr/bin/env bash
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true ]] || exit 2
mode="$1"; folder=raw
case "$mode" in
  gfs) prefix=gfs-long; command=(python hava-atlas-pro/build-long-gfs.py);;
  ecmwf) prefix=ecmwf-early-long; export ATLAS_ECMWF_EARLY=1; command=(python hava-atlas-pro/build-long-hd.py ecmwf europe);;
  ecmwf-hd) prefix=ecmwf-hd-long; export ATLAS_ECMWF_EARLY=0; command=(python hava-atlas-pro/build-long-hd.py ecmwf);;
  ecmwf-europe) prefix=ecmwf-europe-long; export ATLAS_ECMWF_EARLY=0; command=(python hava-atlas-pro/build-long-hd.py ecmwf europe);;
  icon) prefix=icon-long; command=(python hava-atlas-pro/build-long-icon.py icon);;
  aigfs|aifs) folder=world; prefix="$mode"; command=(python hava-atlas-pro/build-ai.py "$mode");;
  world-gfs|world-ecmwf|world-icon) folder=world; prefix="${mode#world-}"; command=(python hava-atlas-pro/build-world.py "$prefix");;
  *) exit 2;;
esac
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
budget="${ATLAS_PUBLISH_LIMIT_SECONDS:-1560}"
[[ "$budget" =~ ^[0-9]+$ ]] && (( budget >= 60 && budget <= 3000 )) || exit 2
limit=$((SECONDS+budget))
failures=0
batch_timeout=240
[[ "$mode" != "gfs" ]] && batch_timeout=540
idle=0
source_failures=0
idle_limit=6
[[ "$mode" == "gfs" ]] && idle_limit=20
attempt=0
# GFS leads often appear one by one; a fixed 24-pass cap can stop a healthy run mid-cycle.
while (( SECONDS < limit )); do
  attempt=$((attempt+1))
  if (( SECONDS >= limit )); then break; fi
  # Isolated checkout: regenerate against the newest published data on a competing push.
  if ! git fetch --depth=1 origin main; then
    failures=$((failures+1)); if (( failures>=5 )); then exit 1; fi
    sleep 5; continue
  fi
  git reset --hard FETCH_HEAD
  # Remove only untracked output from interrupted batches; never touch tracked forecasts.
  git clean -f -- "hava-atlas-pro/$folder/$prefix-*.json" "hava-atlas-pro/$folder/$prefix-*.tmp"
  code=0
  remaining=$((limit-SECONDS))
  (( remaining > 30 )) || break
  duration=$batch_timeout
  (( duration <= remaining )) || duration=$remaining
  timeout "$duration" "${command[@]}" || code=$?
  if (( code != 0 )); then
    if (( code == 124 )); then echo "$mode processing timed out; last verified data is still served"; else echo "$mode produced no update (exit $code); last verified data is still served"; fi
    source_failures=$((source_failures+1))
    if (( source_failures >= 5 )); then echo "Source retry budget exhausted for $mode"; exit 1; fi
    sleep 35; continue
  fi
  source_failures=0
  spec="hava-atlas-pro/$folder/$prefix-*.json"
  if [[ -n "$(git status --porcelain -- "$spec")" ]]; then git add -A -- "$spec"; fi
  if [[ "$mode" == "gfs" ]] && git diff --cached --quiet && python -c 'import json,os;from pathlib import Path; key=os.getenv("ATLAS_REPAIR_RUN"); m=json.loads(Path("hava-atlas-pro/raw/gfs-long"+("-"+key if key else "")+"-meta.json").read_text()); expected=set(range(3,241,3))|set(range(246,385,6)); import datetime as dt; now=dt.datetime.now(dt.timezone.utc); run=dt.datetime.fromisoformat(m["run"]).replace(tzinfo=dt.timezone.utc); target=(now-dt.timedelta(hours=3)).replace(minute=0,second=0,microsecond=0); target=target.replace(hour=target.hour//6*6); raise SystemExit(0 if expected.issubset(set(m["steps"])) and (key or run>=target) else 1)' 2>/dev/null; then
    echo "All 104 GFS forecast leads published"; break
  fi
  if git diff --cached --quiet; then
    idle=$((idle+1))
    if (( idle >= idle_limit )); then echo "No additional verified leads for $mode"; break; fi
    sleep 40; continue
  fi
  git commit -m "Publish verified $mode forecast leads"
  # ECMWF batches can often be replayed over unrelated model commits without downloading again.
  push_verified_batch() {
    if git push origin HEAD:refs/heads/main; then return 0; fi
    [[ "$mode" == ecmwf* || "$mode" == gfs || "$mode" == icon ]] || return 1
    for retry in 1 2 3 4 5; do
      git fetch --depth=1 origin main || continue
      # Explicit parent avoids needing a deep history; conflicting data is never overwritten.
      if ! git rebase --onto FETCH_HEAD HEAD^; then
        git rebase --abort || true
        return 1
      fi
      if git push origin HEAD:refs/heads/main; then return 0; fi
      sleep $((1+RANDOM%4))
    done
    return 1
  }
  if push_verified_batch; then
    failures=0
    idle=0
  else
    failures=$((failures+1))
    echo "Main advanced or was temporarily unavailable; rebuilding from saved data"
    if (( failures>=8 )); then exit 1; fi
    sleep $((5+RANDOM%9))
  fi
done
