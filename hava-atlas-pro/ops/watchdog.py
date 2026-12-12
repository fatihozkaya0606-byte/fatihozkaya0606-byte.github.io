"""Check published forecast coverage and restart idle publishers. No model data is fabricated."""
import datetime as dt
import json
import subprocess
from pathlib import Path

UTC = dt.timezone.utc
ROOT = Path("hava-atlas-pro")
ACTIVE = {"queued", "in_progress", "pending", "requested", "waiting"}
def expected_run(now, latency):
    t = now - dt.timedelta(hours=latency)
    return t.replace(hour=t.hour // 6 * 6, minute=0, second=0, microsecond=0)
def expected_leads(model, hour, world):
    if model == "gfs":
        return set(range(6, 385, 6)) if world else set(range(3, 241, 3)) | set(range(246, 385, 6))
    if model == "ecmwf":
        end = 90 if hour in (6, 18) else 360
        return set(range(6, end + 1, 6)) if world else set(range(3, min(144, end) + 1, 3)) | set(range(150, end + 1, 6))
    if model == "icon":
        end = 120 if hour in (6, 18) else 180
        delta = 6 if world else 3
        return set(range(delta, end + 1, delta))
    return set(range(6, (384 if model == "aigfs" else 360) + 1, 6))
def health(path, model, world, latency, now):
    try:
        d = json.loads((ROOT / path).read_text())
        run = dt.datetime.fromisoformat(d["run"]).replace(tzinfo=UTC)
        target = expected_run(now, latency)
        missing = expected_leads(model, run.hour, world) - set(d["steps"])
        stale = run < target
        return stale or bool(missing), f"{path}: {run:%m-%d %HZ}; missing={len(missing)}, stale={stale}"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return True, f"{path}: invalid or missing metadata: {exc}"
def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, timeout=45)
def main():
    now = dt.datetime.now(UTC)
    groups = {
        "hava-atlas-live-gfs.yml": [("raw/gfs-long-meta.json", "gfs", False, 4.5)],
        "hava-atlas-ecmwf-early.yml": [("raw/ecmwf-early-long-meta.json", "ecmwf", False, 5), ("raw/icon-long-meta.json", "icon", False, 5)],
        "hava-atlas-long.yml": [("raw/ecmwf-hd-long-meta.json", "ecmwf", False, 7), ("raw/ecmwf-europe-long-meta.json", "ecmwf", False, 7)],
        "hava-atlas-ai.yml": [("world/aigfs-meta.json", "aigfs", True, 6), ("world/aifs-meta.json", "aifs", True, 10)],
        "hava-atlas-world.yml": [("world/gfs-meta.json", "gfs", True, 5), ("world/ecmwf-meta.json", "ecmwf", True, 10), ("world/icon-meta.json", "icon", True, 5)],
    }
    errors = []
    for workflow, checks in groups.items():
        results = [health(*check, now) for check in checks]
        # Check all four exact cycle archives, independently of latest metadata.
        if workflow in ("hava-atlas-long.yml","hava-atlas-ecmwf-early.yml"):
            prefixes=("ecmwf-hd-long","ecmwf-europe-long") if workflow=="hava-atlas-long.yml" else ("ecmwf-early-long",)
            latency=7 if workflow=="hava-atlas-long.yml" else 5
            base=expected_run(now,latency)
            for prefix in prefixes:
                for offset in range(4):
                    run=base-dt.timedelta(hours=6*offset)
                    p=ROOT/"raw"/f"{prefix}-{run:%Y%m%d%H}-meta.json"
                    try:
                        m=json.loads(p.read_text())
                        have=set(m["steps"]) if m["run"]==run.strftime("%Y-%m-%dT%H:%M") else set()
                    except (OSError,ValueError,KeyError,TypeError):
                        have=set()
                    missing=expected_leads("ecmwf",run.hour,False)-have
                    results.append((bool(missing),f"{p.name}: missing={len(missing)}"))
        if workflow == "hava-atlas-live-gfs.yml":
            base=expected_run(now,4.5)
            for offset in range(4):
                run=base-dt.timedelta(hours=6*offset)
                p=ROOT/"raw"/f"gfs-long-{run:%Y%m%d%H}-meta.json"
                try:
                    m=json.loads(p.read_text())
                    have=set(m["steps"]) if m["run"]==run.strftime("%Y-%m-%dT%H:%M") else set()
                except (OSError,ValueError,KeyError,TypeError):
                    have=set()
                missing=expected_leads("gfs",run.hour,False)-have
                results.append((bool(missing),f"{p.name}: missing={len(missing)}"))
        for _, message in results:
            print(message, flush=True)
        if not any(bad for bad, _ in results):
            continue
        try:
            runs = json.loads(gh("run", "list", "--workflow", workflow, "--branch", "main", "--limit", "12", "--json", "status,createdAt"))
            if any(run["status"] in ACTIVE for run in runs):
                print(workflow, "already active; no duplicate", flush=True)
                continue
            if runs and now - dt.datetime.fromisoformat(runs[0]["createdAt"].replace("Z","+00:00")) < dt.timedelta(minutes=12):
                print(workflow, "recent attempt; cooldown", flush=True)
                continue
            args = ["workflow", "run", workflow, "--ref", "main"]
            if workflow == "hava-atlas-live-gfs.yml":
                args += ["-f", "recovery_left=4"]
            gh(*args)
            print(workflow, "recovery dispatched", flush=True)
        except (subprocess.SubprocessError, ValueError, KeyError) as exc:
            errors.append(workflow)
            print(workflow, "recovery failed:", exc, flush=True)
    if errors:
        raise SystemExit("Recovery errors: " + ", ".join(errors))
if __name__ == "__main__":
    main()
