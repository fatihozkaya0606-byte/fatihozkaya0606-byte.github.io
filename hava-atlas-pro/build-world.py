"""Global overview, 0.5 degree sampling from original model grids.
One compressed forecast lead per file. Native regional HD files are unchanged.
"""
import importlib.util, sys, os, datetime as dt, json, gzip, base64, time, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
UTC=dt.timezone.utc
ROOT=Path("hava-atlas-pro/world")
ROOT.mkdir(parents=True,exist_ok=True)
KIND=sys.argv[1]
GRID=[-90,-180,.5,361,721]
LA,LO,STEP,NR,NC=GRID
LAT=LA+np.arange(NR)*STEP
LON=LO+np.arange(NC)*STEP
SCALES={"geopotential_500hPa":1,"temperature_2m":10,"temperature_850hPa":10,"pressure_msl":10,"cloud_cover":1,"snowfall":100,"rain":100,"precipitation":100,"snow_depth":1000,"wind_speed_10m":10}
def load(name):
    spec=importlib.util.spec_from_file_location("source",Path(__file__).with_name(name))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
if KIND=="gfs":
    mod=load("build-long-gfs.py")
    mod.LA,mod.LO,mod.STEP,mod.NR,mod.NC=GRID
    mod.LAT_IDX=np.rint((90-LAT)*4).astype(int)
    mod.LON_IDX=np.rint(LON*4).astype(int)%1440
elif KIND=="ecmwf":
    # The global display is 0.5 degrees; use the earlier 0.25-degree IFS feed.
    # HD regional products continue to use their own 0.1-degree feed.
    os.environ["ATLAS_ECMWF_EARLY"]="1"
    mod=load("build-long-hd.py")
    mod.LA,mod.LO,mod.STEP,mod.NR,mod.NC=GRID;mod.LAT=LAT;mod.LON=LON
elif KIND=="icon":
    mod=load("build-long-icon.py")
    mod.LA,mod.LO,mod.STEP,mod.NR,mod.NC=GRID;mod.LAT=LAT;mod.LON=LON
else:raise ValueError(KIND)
def pick():
    now=dt.datetime.now(UTC).replace(minute=0,second=0,microsecond=0)
    now=now.replace(hour=now.hour//6*6)
    for i in range(8):
        run=now-dt.timedelta(hours=6*i)
        try:
            if KIND=="gfs":mod.inventory(mod.url(run,6))
            elif KIND=="ecmwf":mod.eindex(run,6)
            else:
                if mod.requests.head(mod.iurl(run,6,"t_2m"),timeout=20).status_code!=200:continue
            return run
        except (FileNotFoundError,mod.requests.RequestException):continue
    raise ValueError("No world source cycle")
def iconmap(run):
    from scipy.spatial import cKDTree
    lat,kl=mod.icoord(run,"clat");lon,ko=mod.icoord(run,"clon")
    uid=kl.get("uuidOfHGrid")
    if not uid or uid!=ko.get("uuidOfHGrid") or lat.size!=lon.size:raise ValueError("ICON grid mismatch")
    if np.nanmax(np.abs(lat))<=np.pi/2+.01:lat=np.rad2deg(lat)
    if np.nanmax(np.abs(lon))<=np.pi+.01:lon=np.rad2deg(lon)
    def xyz(a,b):
        a,b=np.deg2rad(a),np.deg2rad(b)
        return np.stack([np.cos(a)*np.cos(b),np.cos(a)*np.sin(b),np.sin(a)],axis=-1)
    yy,xx=np.meshgrid(LAT,LON,indexing="ij")
    dist,idx=cKDTree(xyz(lat,lon)).query(xyz(yy.ravel(),xx.ravel()))
    if dist.max()>.005:raise ValueError("ICON world coverage incomplete")
    return idx,lat.size,uid
def encode(a,scale):
    if a is None:a=np.full((NR,NC),np.nan,dtype=np.float32)
    a=np.asarray(a);b=np.full((NR,NC),-32768,dtype="<i2");ok=np.isfinite(a)
    b[ok]=np.clip(np.rint(a[ok]*scale),-32767,32767).astype("<i2")
    return {"scale":scale,"b64":base64.b64encode(gzip.compress(b.tobytes(),compresslevel=3)).decode("ascii")}
def write(path,doc):
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(doc,separators=(",",":")));os.replace(tmp,path)
def main():
    run=pick();key=run.strftime("%Y%m%d%H");runstr=run.strftime("%Y-%m-%dT%H:%M")
    prefix=KIND+"-"+key
    # Publish 6-hourly global overview; high resolution regional charts retain native lead spacing.
    steps=list(range(6,91 if KIND=="ecmwf" and run.hour in (6,18) else 385 if KIND=="gfs" else 361 if KIND!="icon" else 121 if run.hour in (6,18) else 181,6))
    previous=ROOT/f"{KIND}-meta.json"
    current=json.loads(previous.read_text()) if previous.exists() else None
    if current and current["run"]>runstr:return
    mapping=iconmap(run) if KIND=="icon" else None
    def raw(s):
        if KIND=="ecmwf":return mod.eframe(run,s)
        if KIND=="icon":return mod.iframe(run,s,mapping)
        return mod.frame(run,s)
    source={"gfs":"NOAA/NCEP GFS 0.25 sampled 0.5","ecmwf":"ECMWF IFS Open Data (CC BY 4.0), sampled 0.5","icon":"DWD ICON Global Open Data, sampled 0.5"}[KIND]
    model={"gfs":"gfs_seamless","ecmwf":"ecmwf_ifs025","icon":"icon_seamless"}[KIND]
    def build(s):
        path=ROOT/f"{prefix}-{s:03}.json"
        if path.exists():return s
        try:
            f=raw(s)
            if KIND!="gfs":
                prev=raw(s-6) if s>6 else {"total_water":0,"snow_water":0}
                delta=f.pop("total_water")-prev["total_water"]; ds=f.pop("snow_water")-prev["snow_water"]
                if np.nanmin(delta)<-1 or np.nanmin(ds)<-1:raise ValueError("Unexpected accumulation reset")
                p=np.maximum(delta,0)/6
                snow=np.maximum(ds,0)/6
                f["precipitation"]=p;f["snowfall"]=snow;f["rain"]=np.maximum(p-snow,0)
            for k in ("temperature_2m","temperature_850hPa","pressure_msl","rain","snowfall"):
                if f.get(k) is None or np.isfinite(f[k]).mean()<.98:raise ValueError("Incomplete "+k)
            doc={"schema":2,"encoding":"gzip-int16-le","source":source+(" (native 0.25°)" if KIND=="ecmwf" else ""),"model":model,"run":runstr,"at":int(time.time()*1000),"grid":GRID,"steps":[s],"fields":{k:encode(f.get(k),v) for k,v in SCALES.items()}}
            write(path,doc);print("Published world",KIND,key,s,flush=True);return s
        except (FileNotFoundError,ValueError,RuntimeError,mod.requests.RequestException) as e:
            print("World lead unavailable",s,type(e).__name__,str(e)[:160],flush=True);return None
    # Probe availability before expensive downloads. Only the latest available lead range is attempted.
    def exists(s):
        try:
            if KIND=="gfs":mod.inventory(mod.url(run,s))
            elif KIND=="ecmwf":mod.eindex(run,s)
            else:return mod.requests.head(mod.iurl(run,s,"t_2m"),timeout=20).status_code==200
            return True
        except (FileNotFoundError,mod.requests.RequestException):return False
    # Do not wait for dozens of later source files before publishing the first frame.
    # Scan only a bounded window of missing leads and publish each verified batch.
    candidates=[s for s in steps if not (ROOT/f"{prefix}-{s:03}.json").exists()][:16]
    with ThreadPoolExecutor(max_workers=4) as pool:missing=[s for s,ok in zip(candidates,pool.map(exists,candidates)) if ok]
    with ThreadPoolExecutor(max_workers=2 if KIND!="gfs" else 3) as pool:list(pool.map(build,missing[:16]))
    done=[s for s in steps if (ROOT/f"{prefix}-{s:03}.json").exists()]
    if not done:raise ValueError("No validated world forecast")
    if current and current["run"]==runstr and not set(current["steps"]).issubset(done):return
    if current and current["run"]==runstr and current["steps"]==done and (ROOT/f"{prefix}-meta.json").exists():return
    meta={"run":runstr,"source":source,"model":model,"grid":GRID,"steps":done,"at":int(time.time()*1000)}
    write(ROOT/f"{prefix}-meta.json",meta);write(ROOT/f"{KIND}-meta.json",meta)
    # Retain 4 runs in world mode; regional archives are independent.
    keys=sorted({m.group(1) for p in ROOT.glob(KIND+"-*-meta.json") if (m:=re.fullmatch(KIND+r"-(\d{10})-meta\.json",p.name))},reverse=True)
    for old in keys[4:]:
        for f in ROOT.glob(KIND+"-"+old+"-*.json"):f.unlink()
if __name__=="__main__":main()
