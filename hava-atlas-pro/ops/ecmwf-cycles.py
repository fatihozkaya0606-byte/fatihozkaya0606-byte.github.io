#!/usr/bin/env python3
"""Fairly service each ECMWF IFS UTC cycle, including missing intermediate runs."""
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT=Path("hava-atlas-pro/raw")
UTC=dt.timezone.utc
def expected(hour):
    return set(range(3,91,3)) if hour in (6,18) else set(range(3,145,3))|set(range(150,361,6))
def pending(prefix,now):
    base=now.replace(hour=now.hour//6*6,minute=0,second=0,microsecond=0)
    jobs=[]
    for offset in range(5):
        run=base-dt.timedelta(hours=offset*6)
        age=(now-run).total_seconds()/3600
        if age< (3 if prefix=="ecmwf-early-long" else 5):continue
        stamp=run.strftime("%Y%m%d%H")
        try:
            m=json.loads((ROOT/f"{prefix}-{stamp}-meta.json").read_text())
            have=set(m["steps"]) if m["run"]==run.strftime("%Y-%m-%dT%H:%M") else set()
        except (OSError,ValueError,KeyError,TypeError):
            have=set()
        missing=expected(run.hour)-have
        if missing:jobs.append((stamp,len(missing),len(have)))
    # Finish nearly complete runs, then prefer the newest. Each due run gets a turn.
    return sorted(jobs,key=lambda x:(not (0<x[1]<=9 and x[2]>0),-int(x[0])))
def main():
    mode=sys.argv[1]
    prefix={"ecmwf":"ecmwf-early-long","ecmwf-hd":"ecmwf-hd-long","ecmwf-europe":"ecmwf-europe-long"}[mode]
    deadline=time.monotonic()+1800
    while time.monotonic()+60<deadline:
        subprocess.run(["git","fetch","--depth=1","origin","main"],check=True)
        subprocess.run(["git","reset","--hard","FETCH_HEAD"],check=True)
        jobs=pending(prefix,dt.datetime.now(UTC))
        if not jobs:return
        for stamp,missing,have in jobs:
            budget=min(210,int(deadline-time.monotonic())-10)
            if budget<60:return
            env=dict(os.environ,ATLAS_EXACT_DATE=stamp[:8],ATLAS_ECMWF_HOUR=stamp[8:],ATLAS_PUBLISH_LIMIT_SECONDS=str(budget))
            env.pop("ATLAS_BACKFILL",None)
            print(f"{mode} {stamp}: {have} ready, {missing} missing; allotted {budget}s",flush=True)
            subprocess.run(["bash","hava-atlas-pro/publish-progressive.sh",mode],env=env,check=False)
        if time.monotonic()+70>=deadline:return
        time.sleep(10)
if __name__=="__main__":main()
