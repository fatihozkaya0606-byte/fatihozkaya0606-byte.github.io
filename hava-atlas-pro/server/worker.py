"""Independent persistent Atlas producer; no git push or GitHub token required."""
import datetime as dt
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("ATLAS_RAW_DIR", "/data/raw"))
DATA.mkdir(parents=True, exist_ok=True)
UTC = dt.timezone.utc
LOCK = threading.Lock()
STATUS = {}
TIERS = {"ecmwf-early-long": ("1", ("ecmwf", "europe")),
         "ecmwf-hd-long": ("0", ("ecmwf",)),
         "ecmwf-europe-long": ("0", ("ecmwf", "europe"))}

def atomic_json(target, doc):
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc))
    os.replace(tmp, target)

def health():
    with LOCK:
        status = dict(STATUS)
    atomic_json(DATA.parent / "health.json",
                {"service": "hava-atlas-live-v1", "time": dt.datetime.now(UTC).isoformat(),
                 "workers": status})

def run(script, args=(), extra=None):
    env = {**os.environ, "ATLAS_RAW_DIR": str(DATA), **(extra or {})}
    try:
        result = subprocess.run([sys.executable, str(BASE / script), *args], env=env, timeout=540)
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        print("Worker batch timed out", script, flush=True)
        return False

def expected(hour):
    return set(range(3, 91, 3)) if hour in (6, 18) else set(range(3, 145, 3)) | set(range(150, 361, 6))

def pending(prefix, now, data=DATA):
    base = now.replace(hour=now.hour // 6 * 6, minute=0, second=0, microsecond=0)
    jobs = []
    for offset in range(8):
        cycle = base - dt.timedelta(hours=6 * offset)
        age = (now - cycle).total_seconds() / 3600
        if age < (3.5 if prefix == "ecmwf-early-long" else 5.5):
            continue
        key = cycle.strftime("%Y%m%d%H")
        try:
            m = json.loads((data / f"{prefix}-{key}-meta.json").read_text())
            have = set(m["steps"]) if m["run"] == cycle.strftime("%Y-%m-%dT%H:%M") else set()
        except (OSError, ValueError, KeyError, TypeError):
            have = set()
        if expected(cycle.hour) - have:
            jobs.append(cycle)
    return jobs

def cycle_gfs():
    return run("build-long-gfs.py")

def cycle_ecmwf(prefix):
    early, args = TIERS[prefix]
    jobs = pending(prefix, dt.datetime.now(UTC))
    if not jobs:
        return True
    # Try the latest incomplete run on every pass, then one older run.
    # Do not block new data on a complete or missing previous cycle.
    for cycle in jobs[:2]:
        result = run("build-long-hd.py", args, {"ATLAS_ECMWF_EARLY": early,
                     "ATLAS_EXACT_DATE": cycle.strftime("%Y%m%d"),
                     "ATLAS_ECMWF_HOUR": cycle.strftime("%H")})
        if result:
            return True
    return False

def loop(name, fn):
    while True:
        ok = False
        try:
            ok = fn()
        except Exception as exc:
            print(name, type(exc).__name__, flush=True)
        with LOCK:
            STATUS[name] = {"last_batch_ok": ok, "checked_at": dt.datetime.now(UTC).isoformat()}
        time.sleep(45)

if __name__ == "__main__":
    workers = {"gfs-long": cycle_gfs, **{p: (lambda p=p: cycle_ecmwf(p)) for p in TIERS}}
    for name, fn in workers.items():
        threading.Thread(target=loop, args=(name, fn), daemon=True).start()
    while True:
        health()
        time.sleep(30)
