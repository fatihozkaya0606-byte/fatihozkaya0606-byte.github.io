"""Independent persistent Atlas data producer. Run on a server, not in GitHub Actions."""
import datetime as dt, json, os, subprocess, sys, threading, time
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
DATA=Path(os.environ.get("ATLAS_RAW_DIR","/data/raw"))
DATA.mkdir(parents=True,exist_ok=True)
def health():
    target=DATA.parent/"health.json"
    tmp=target.with_suffix(".tmp")
    tmp.write_text(json.dumps({"service":"hava-atlas-live-v1","time":dt.datetime.now(dt.timezone.utc).isoformat()}))
    os.replace(tmp,target)
def run(script,args=(),extra=None):
    env={**os.environ,"ATLAS_RAW_DIR":str(DATA),**(extra or {})}
    try:
        result=subprocess.run([sys.executable,str(BASE/script),*args],env=env,timeout=420)
        return result.returncode==0
    except subprocess.TimeoutExpired:
        print("Worker batch timed out",script,flush=True);return False
def cycle_gfs():
    return run("build-long-gfs.py")
def cycle_ecmwf():
    now=dt.datetime.now(dt.timezone.utc)
    now=now.replace(hour=now.hour//6*6,minute=0,second=0,microsecond=0)
    for offset in (0,6,12):
        d=now-dt.timedelta(hours=offset)
        if run("build-long-hd.py",("ecmwf","europe"),{"ATLAS_ECMWF_EARLY":"1","ATLAS_EXACT_DATE":d.strftime("%Y%m%d"),"ATLAS_ECMWF_HOUR":d.strftime("%H")}):return True
    return False
def loop(fn):
    while True:
        try:fn()
        except Exception as exc:print(fn.__name__,exc,flush=True)
        time.sleep(45)
if __name__=="__main__":
    for fn in (cycle_gfs,cycle_ecmwf):threading.Thread(target=loop,args=(fn,),daemon=True).start()
    while True:health();time.sleep(30)
