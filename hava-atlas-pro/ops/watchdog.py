"""Check published forecast coverage and restart idle publishers. No model data is fabricated."""
import datetime as dt
import json
import subprocess
from pathlib import Path

UTC = dt.timezone.utc
ROOT = Path("hava-atlas-pro")
ACTIVE = {"queued", "in_progress", "pending", "requested", "waiting"}
def retry_cooldown(workflow, runs):
    """Bound retries without waiting 45 minutes after a short failed run."""
    if workflow.startswith("atlas-wrf-"):
        return dt.timedelta(hours=12)
    return dt.timedelta(minutes=5 if runs and runs[0].get("conclusion") in {"failure", "timed_out", "cancelled"} else 12)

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
def present(path):
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False
def actual_leads(path, meta, run):
    # Never treat metadata alone as proof that forecast payloads exist.
    path = Path(path)
    prefix = path.name.removesuffix("-meta.json")
    stamp = run.strftime("%Y%m%d%H")
    if not prefix.endswith("-" + stamp):
        prefix += "-" + stamp
    steps = set(meta["steps"])
    if meta.get("frame_schema") == 1:
        return {s for s in steps if present(path.parent / f"{prefix}-frame-{s:03d}.json")}
    if path.parent.name == "world":
        return {s for s in steps if present(path.parent / f"{prefix}-{s:03d}.json")}
    try:
        payload = json.loads((path.parent / f"{prefix}.json").read_text())
        if payload["run"] != meta["run"] or not payload.get("fields") or payload.get("grid") != meta.get("grid"):
            return set()
        return steps & set(payload["steps"])
    except (OSError, ValueError, KeyError, TypeError):
        return set()
def wrf_health(path, source, now):
    try:
        p = Path(path)
        m = json.loads(p.read_text())
        run = dt.datetime.fromisoformat(m["run"].replace("Z", "+00:00"))
        domains = m["domains"]
        valid = (m["schema"] == "atlas-wrf-arw-v1" and m["source"] == source
                 and len(domains) == 2 and {d["km"] for d in domains} == {3, 9}
                 and all(present(p.parent / d["grid"]) and
                         {f["lead"] for f in d["frames"]} == set(range(25)) and
                         all(present(p.parent / f["file"]) for f in d["frames"])
                         for d in domains))
        stale = now - run > dt.timedelta(hours=36)
        return not valid or stale, f"{path}: {run.isoformat()}, files={valid}, stale={stale}"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return True, f"{path}: {exc}"
def health(path, model, world, latency, now):
    try:
        d = json.loads((ROOT / path).read_text())
        run = dt.datetime.fromisoformat(d["run"]).replace(tzinfo=UTC)
        target = expected_run(now, latency)
        missing = expected_leads(model, run.hour, world) - actual_leads(ROOT / path, d, run)
        stale = run < target
        return stale or bool(missing), f"{path}: {run:%m-%d %HZ}; missing={len(missing)}, stale={stale}"
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return True, f"{path}: invalid or missing metadata: {exc}"
def gh(*args):
    return subprocess.check_output(["gh", *args], text=True, timeout=45)
def main():
    now = dt.datetime.now(UTC)
    groups = {
        "hava-atlas-live-gfs.yml": [("raw/gfs-long-meta.json", "gfs", False, 3)],
        "hava-atlas-ecmwf-fast.yml": [("raw/ecmwf-fast-tr-long-meta.json", "ecmwf", False, 6), ("raw/ecmwf-fast-long-meta.json", "ecmwf", False, 6)],
        "hava-atlas-ecmwf-early.yml": [("raw/ecmwf-early-long-meta.json", "ecmwf", False, 3.5), ("raw/icon-long-meta.json", "icon", False, 5)],
        "hava-atlas-long.yml": [("raw/ecmwf-hd-long-meta.json", "ecmwf", False, 5.5), ("raw/ecmwf-europe-long-meta.json", "ecmwf", False, 5.5)],
        "hava-atlas-ai.yml": [("world/aigfs-meta.json", "aigfs", True, 6), ("world/aifs-meta.json", "aifs", True, 10)],
        "hava-atlas-world.yml": [("world/gfs-meta.json", "gfs", True, 5), ("world/ecmwf-meta.json", "ecmwf", True, 10), ("world/icon-meta.json", "icon", True, 5)],
        "atlas-wrf-pilot.yml": [],
        "atlas-wrf-ecmwf.yml": [],
    }
    errors = []
    for workflow, checks in groups.items():
        results = [health(*check, now) for check in checks]
        if workflow == "atlas-wrf-pilot.yml":
            results.append(wrf_health("wrf-atlas/published/latest/manifest.json", "WRF-ARW / GFS", now))
        elif workflow == "atlas-wrf-ecmwf.yml":
            results.append(wrf_health("wrf-atlas/published/ecmwf/latest/manifest.json", "WRF-ARW / ECMWF", now))
        # Check all four exact cycle archives, independently of latest metadata.
        if workflow in ("hava-atlas-long.yml","hava-atlas-ecmwf-early.yml"):
            prefixes=("ecmwf-hd-long","ecmwf-europe-long") if workflow=="hava-atlas-long.yml" else ("ecmwf-early-long",)
            latency=5.5 if workflow=="hava-atlas-long.yml" else 3.5
            base=expected_run(now,latency)
            for prefix in prefixes:
                for offset in range(4):
                    run=base-dt.timedelta(hours=6*offset)
                    p=ROOT/"raw"/f"{prefix}-{run:%Y%m%d%H}-meta.json"
                    try:
                        m=json.loads(p.read_text())
                        have=actual_leads(p,m,run) if m["run"]==run.strftime("%Y-%m-%dT%H:%M") else set()
                    except (OSError,ValueError,KeyError,TypeError):
                        have=set()
                    missing=expected_leads("ecmwf",run.hour,False)-have
                    results.append((bool(missing),f"{p.name}: missing={len(missing)}"))
        if workflow == "hava-atlas-live-gfs.yml":
            base=expected_run(now,3)
            for offset in range(4):
                run=base-dt.timedelta(hours=6*offset)
                p=ROOT/"raw"/f"gfs-long-{run:%Y%m%d%H}-meta.json"
                try:
                    m=json.loads(p.read_text())
                    have=actual_leads(p,m,run) if m["run"]==run.strftime("%Y-%m-%dT%H:%M") else set()
                except (OSError,ValueError,KeyError,TypeError):
                    have=set()
                missing=expected_leads("gfs",run.hour,False)-have
                results.append((bool(missing),f"{p.name}: missing={len(missing)}"))
        # Check independently published AI and world cycle archives, not just latest.
        if workflow in ("hava-atlas-ai.yml", "hava-atlas-world.yml"):
            for path, model, world, latency in checks:
                base = expected_run(now, latency)
                for offset in range(2):
                    run = base - dt.timedelta(hours=6*offset)
                    p = ROOT / "world" / f"{model}-{run:%Y%m%d%H}-meta.json"
                    try:
                        m = json.loads(p.read_text())
                        have = actual_leads(p,m,run) if m["run"] == run.strftime("%Y-%m-%dT%H:%M") else set()
                    except (OSError, ValueError, KeyError, TypeError):
                        have = set()
                    missing = expected_leads(model,run.hour,world) - have
                    results.append((bool(missing),f"{p.name}: missing={len(missing)}"))
        for _, message in results:
            print(message, flush=True)
        if not any(bad for bad, _ in results):
            continue
        try:
            runs = json.loads(gh("run", "list", "--workflow", workflow, "--branch", "main", "--limit", "12", "--json", "status,createdAt,conclusion"))
            if any(run["status"] in ACTIVE for run in runs):
                print(workflow, "already active; no duplicate", flush=True)
                continue
            if runs and now - dt.datetime.fromisoformat(runs[0]["createdAt"].replace("Z","+00:00")) < retry_cooldown(workflow, runs):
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

