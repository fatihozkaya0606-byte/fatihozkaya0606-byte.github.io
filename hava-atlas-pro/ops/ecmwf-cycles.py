#!/usr/bin/env python3
"""Fairly service each ECMWF IFS UTC cycle, prioritising 00/12 UTC and retaining 06/18 UTC."""
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import tempfile

ROOT=Path("hava-atlas-pro/raw")
UTC=dt.timezone.utc
def expected(hour):
    return set(range(3,91,3)) if hour in (6,18) else set(range(3,145,3))|set(range(150,361,6))
def pending(prefix,now,root=ROOT):
    base=now.replace(hour=now.hour//6*6,minute=0,second=0,microsecond=0)
    jobs=[]
    for offset in range(5):
        run=base-dt.timedelta(hours=offset*6)
        age=(now-run).total_seconds()/3600
        # Probe slightly before the normal delivery window; source_ready verifies real files.
        if age< (3.5 if prefix=="ecmwf-early-long" else 5.5):continue
        stamp=run.strftime("%Y%m%d%H")
        try:
            m=json.loads((root/f"{prefix}-{stamp}-meta.json").read_text())
            have=set(m["steps"]) if m["run"]==run.strftime("%Y-%m-%dT%H:%M") else set()
            if m.get("frame_schema")==1:
                have={lead for lead in have if (root/f"{prefix}-{stamp}-frame-{lead:03d}.json").is_file()}
            elif not (root/f"{prefix}-{stamp}.json").is_file():
                have=set()
        except (OSError,ValueError,KeyError,TypeError):
            have=set()
        missing=expected(run.hour)-have
        if missing:jobs.append((stamp,len(missing),len(have)))
    # Check the newest cycle first, then give every earlier incomplete run a bounded turn.
    return sorted(jobs,key=lambda x:(x[0][-2:] in ('06','18'),-int(x[0])))
def budget_for(index,remaining):
    # One HD batch may need the entire 540-second builder timeout plus git publication.
    # Give the latest eligible cycle extra time, without changing any GFS jobs.
    return min(900 if index==0 else 660, max(0,int(remaining)-45))
def priority_release_window(prefix,stamp,now):
    # Public 00/12 data can appear hours after commercial delivery.
    # During the likely release window, avoid long historical repair batches.
    cycle=dt.datetime.strptime(stamp,"%Y%m%d%H").replace(tzinfo=UTC)
    age=(now-cycle).total_seconds()/3600
    if cycle.hour not in (0,12):return False
    return (6.5<=age<10.5) if prefix=="ecmwf-early-long" else (8.5<=age<12.5)

def source_ready(prefix,stamp,lead=3):
    import requests
    run=dt.datetime.strptime(stamp,"%Y%m%d%H")
    early=prefix=="ecmwf-early-long"
    resol="0p25" if early else "0p1"
    roots=("https://data.ecmwf.int/forecasts","https://storage.googleapis.com/ecmwf-open-data","https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com","https://data.ecmwf.int/s3/opendata","https://ai4edataeuwest.blob.core.windows.net/ecmwf")
    for suffix in (("",) if early else ("-sfc","-pl")):
        ready=False
        for root in roots:
            url=f"{root}/{run:%Y%m%d}/{run:%H}z/ifs/{resol}/oper/{stamp}0000-{lead}h-oper-fc{suffix}.index"
            try:
                if root.startswith("https://ai4edataeuwest.blob.core.windows.net/"):
                    token=requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/ai4edataeuwest/ecmwf",timeout=(3,8))
                    token.raise_for_status()
                    url+="?"+token.json()["token"].lstrip("?")
                response=requests.get(url,timeout=(3,8))
                if response.status_code!=200:
                    print(f"ECMWF {stamp} +{lead:03} {suffix or 'combined'} index HTTP {response.status_code}: {root}",flush=True)
                    continue
                rows=[json.loads(line) for line in response.text.splitlines() if line.strip()]
                if rows and all(isinstance(row,dict) and "_offset" in row and "_length" in row for row in rows):
                    ready=True
                    break
            except (requests.RequestException,ValueError,KeyError) as exc:
                print(f"ECMWF {stamp} index check: {root}: {type(exc).__name__}",flush=True)
        if not ready:return False
    return True
def self_test():
    now=dt.datetime(2026,12,4,14,47,tzinfo=UTC)
    with tempfile.TemporaryDirectory() as directory:
        root=Path(directory)
        prefix="ecmwf-hd-long"
        (root/f"{prefix}-2026120400-meta.json").write_text(json.dumps({"run":"2026-12-04T00:00","steps":list(expected(0))}))
        (root/f"{prefix}-2026120318-meta.json").write_text(json.dumps({"run":"2026-12-03T18:00","steps":list(expected(18))}))
        for stamp in ("2026120400","2026120318"):
            (root/f"{prefix}-{stamp}.json").write_text("{}")
        jobs=pending(prefix,now,root)
        assert jobs[0]==('2026120312',84,0),jobs
        assert ('2026120406',30,0) in jobs,jobs
        assert not any(x[0] in ("2026120400","2026120318","2026120412") for x in jobs)
        assert budget_for(0,1800)==900
        assert budget_for(1,900)==660
        assert budget_for(0,500)==455
        evening=dt.datetime(2026,12,10,18,0,tzinfo=UTC)
        assert pending("ecmwf-early-long",evening,root)[0][0]=="2026121012"
        assert any(x[0]=="2026121006" for x in pending("ecmwf-early-long",evening,root))
        assert pending("ecmwf-hd-long",evening,root)[0][0]=="2026121012"
        assert pending("ecmwf-early-long",evening-dt.timedelta(hours=2,minutes=30),root)[0][0]=="2026121012"
        assert pending("ecmwf-hd-long",evening-dt.timedelta(minutes=30),root)[0][0]=="2026121012"
        assert priority_release_window("ecmwf-early-long","2026121012",evening+dt.timedelta(hours=1))
        assert not priority_release_window("ecmwf-hd-long","2026121012",evening+dt.timedelta(hours=1))
        assert priority_release_window("ecmwf-hd-long","2026121012",evening+dt.timedelta(hours=3))
        assert not priority_release_window("ecmwf-early-long","2026121006",evening)
        broken="2026120400"
        (root/f"{prefix}-{broken}.json").unlink()
        assert any(x[0]==broken and x[2]==0 for x in pending(prefix,now,root))
    print("PASS: 00/12 UTC priority with 06/18 UTC, early verified source probes, completed archives preserved, bounded publication budgets",flush=True)
def main():
    mode=sys.argv[1]
    if mode=="--self-test":
        self_test()
        return
    prefix={"ecmwf":"ecmwf-early-long","ecmwf-hd":"ecmwf-hd-long","ecmwf-europe":"ecmwf-europe-long"}[mode]
    # Keep a main-cycle publisher alive across delayed upstream releases and
    # unreliable GitHub scheduled starts; bounded by the workflow timeout.
    worker_seconds=max(1800,min(7200,int(os.getenv("ATLAS_ECMWF_WORKER_SECONDS","5400"))))
    deadline=time.monotonic()+worker_seconds
    def finish():
        # A bounded worker exiting with an incomplete exact cycle is not a success.
        remaining=pending(prefix,dt.datetime.now(UTC))
        if remaining:
            print(f"{mode}: incomplete exact cycles: {remaining}",flush=True)
            raise SystemExit(75)
    while time.monotonic()+180<deadline:
        subprocess.run(["git","fetch","--depth=1","origin","main"],check=True)
        subprocess.run(["git","reset","--hard","FETCH_HEAD"],check=True)
        jobs=pending(prefix,dt.datetime.now(UTC))
        if not jobs:
            # If the next main run becomes eligible during this worker's
            # remaining lifetime, do not exit before the first source probe.
            now=dt.datetime.now(UTC)
            base=now.replace(hour=now.hour//6*6,minute=0,second=0,microsecond=0)
            latency=3.5 if prefix=="ecmwf-early-long" else 5.5
            due=base+dt.timedelta(hours=latency)
            if due<=now:due+=dt.timedelta(hours=6)
            wait=(due-now).total_seconds()
            if 0<wait<deadline-time.monotonic()-180:
                print(f"{mode}: next main cycle probe at {due.isoformat()}",flush=True)
                time.sleep(min(wait,120))
                continue
            return
        attempted=False
        newest=jobs[0][0]
        priority=priority_release_window(prefix,newest,dt.datetime.now(UTC))
        for index,(stamp,missing,have) in enumerate(jobs):
            if index>0 and priority:break
            if time.monotonic()+180>=deadline:return finish()
            # A cycle with no first lead available must not block older verified data repair.
            if not source_ready(prefix,stamp):
                print(f"{mode} {stamp}: source first lead not yet available",flush=True)
                continue
            budget=budget_for(index,deadline-time.monotonic())
            if budget<180:return finish()
            attempted=True
            env=dict(os.environ,ATLAS_EXACT_DATE=stamp[:8],ATLAS_ECMWF_HOUR=stamp[8:],ATLAS_PUBLISH_LIMIT_SECONDS=str(budget))
            env.pop("ATLAS_BACKFILL",None)
            print(f"{mode} {stamp}: {have} ready, {missing} missing; allotted {budget}s",flush=True)
            result=subprocess.run(["bash","hava-atlas-pro/publish-progressive.sh",mode],env=env,check=False)
            print(f"{mode} {stamp}: publisher exit {result.returncode}",flush=True)
            # Give the newest main run first claim on each worker pass.
            # Continue servicing other eligible cycles; exit zero does not imply completion.
        if time.monotonic()+190>=deadline:return finish()
        # A source 404 is not a completed forecast. Keep probing this cycle
        # throughout the bounded worker lifetime, even if no other work is ready.
        if not attempted:
            print(f"{mode}: source pending; retry in 60 seconds",flush=True)
            time.sleep(60)
            continue
        time.sleep(10)
    finish()
if __name__=="__main__":main()
