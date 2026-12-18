"""Decode original NOAA GFS pgrb2.0p25 records from the public NOAA S3 archive."""
import gzip, base64, datetime as dt, json, os, re, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests
import numpy as np
from eccodes import codes_new_from_message, codes_get, codes_get_values, codes_release
UTC=dt.timezone.utc
ROOT=Path(os.getenv("ATLAS_RAW_DIR","hava-atlas-pro/raw"))
ROOT.mkdir(parents=True,exist_ok=True)
LA,LO,STEP,NR,NC=29.,-20.,.25,173,273
LAT_IDX=np.rint((90-(LA+np.arange(NR)*STEP))*4).astype(int)
LON_IDX=np.rint((LO+np.arange(NC)*STEP)*4).astype(int)%1440
BUCKET="https://noaa-gfs-bdp-pds.s3.amazonaws.com"
NOMADS="https://nomads.ncep.noaa.gov/pub/data/nccf/com/gfs/prod"
GOOGLE="https://storage.googleapis.com/global-forecast-system"
AZURE="https://noaagfs.blob.core.windows.net/gfs"
ORIGINS=(BUCKET,GOOGLE,AZURE,NOMADS)
STEPS=list(range(0,241,3))+list(range(246,385,6))
SPECS={"geopotential_500hPa":("HGT","500 mb"),"temperature_2m":("TMP","2 m above ground"),"temperature_850hPa":("TMP","850 mb"),"pressure_msl":("PRMSL","mean sea level"),"cloud_cover":("TCDC","entire atmosphere"),"rate":("PRATE","surface"),"snowcat":("CSNOW","surface"),"raincat":("CRAIN","surface"),"snow_depth":("SNOD","surface"),"u":("UGRD","10 m above ground"),"v":("VGRD","10 m above ground")}
def url(run,step,origin=BUCKET):
    h=run.strftime("%H")
    return f"{origin}/gfs.{run:%Y%m%d}/{h}/atmos/gfs.t{h}z.pgrb2.0p25.f{step:03}"
def get(url,headers=None):
    for attempt in range(3):
        try:
            r=requests.get(url,headers=headers,timeout=(15,90))
            if r.status_code==404:raise FileNotFoundError(url)
            r.raise_for_status()
            if headers and "Range" in headers and r.status_code!=206:raise RuntimeError("Expected HTTP 206")
            return r
        except FileNotFoundError:raise
        except (requests.RequestException,RuntimeError):
            if attempt==2:raise
            time.sleep(2**attempt)
def inventory(u):
    rows=[]
    for line in get(u+".idx").text.splitlines():
        p=line.split(":")
        if len(p)>=6 and p[1].isdigit():rows.append((int(p[1]),p[3],p[4],p[5]))
    if not rows:raise ValueError("Empty GRIB index")
    return rows
def record(u,rows,field,level):
    hits=[i for i,x in enumerate(rows) if x[1]==field and (x[2]==level or (level=="entire atmosphere" and x[2].startswith(level)))]
    if not hits:return None
    i=next((k for k in hits if re.fullmatch(r"(?:\d+ hour fcst|anl)",rows[k][3])),hits[0])
    off=rows[i][0]
    end=next((str(x[0]-1) for x in rows[i+1:] if x[0]>off),"")
    msg=get(u,{"Range":f"bytes={off}-{end}"}).content
    if not msg.startswith(b"GRIB") or not msg.endswith(b"7777"):raise ValueError("Invalid GRIB message")
    gid=codes_new_from_message(msg)
    try:
        expected=re.search(r"gfs\.(\d{8})/(\d{2})/atmos/gfs\.t\d{2}z\.pgrb2\.0p25\.f(\d{3})$",u)
        if not expected:
            expected=re.search(r"aigfs\.(\d{8})/(\d{2})/model/atmos/grib2/aigfs\.t\2z\.(?:sfc|pres)\.f(\d{3})(?:\.grib2)?$",u)
        if not expected or int(codes_get(gid,"dataDate"))!=int(expected[1]) or int(codes_get(gid,"dataTime"))!=int(expected[2])*100 or int(codes_get(gid,"endStep"))!=int(expected[3]):raise ValueError("Unexpected GFS run or lead")
        ni,nj=int(codes_get(gid,"Ni")),int(codes_get(gid,"Nj"))
        if (ni,nj)!=(1440,721) or abs(float(codes_get(gid,"iDirectionIncrementInDegrees"))-.25)>1e-6 or abs(float(codes_get(gid,"latitudeOfFirstGridPointInDegrees"))-90)>1e-6 or abs(float(codes_get(gid,"longitudeOfFirstGridPointInDegrees")))>1e-6 or int(codes_get(gid,"jScansPositively")) or int(codes_get(gid,"iScansNegatively")) or int(codes_get(gid,"jPointsAreConsecutive")):raise ValueError("Unexpected grid orientation")
        a=np.asarray(codes_get_values(gid),dtype=np.float32).reshape(nj,ni)[np.ix_(LAT_IDX,LON_IDX)].copy()
        a[~np.isfinite(a)|(np.abs(a)>1e9)]=np.nan
        return a
    finally:codes_release(gid)
def frame_from(run,step,origin):
    u=url(run,step,origin);rows=inventory(u);out={k:record(u,rows,*spec) for k,spec in SPECS.items()}
    # F000 is the actual analysis, not a forecast interval; optional weather-rate records may be absent.
    required=["temperature_2m","temperature_850hPa","pressure_msl"] if step==0 else ["temperature_2m","pressure_msl","cloud_cover","rate","snowcat","raincat"]
    if any(out[k] is None or np.isfinite(out[k]).mean()<.99 for k in required):raise ValueError(f"Missing required fields +{step}: "+str([k for k in required if out[k] is None]))
    for k in ("temperature_2m","temperature_850hPa"):
        if out[k] is not None:out[k]-=273.15
    out["pressure_msl"]/=100
    if out["cloud_cover"] is not None:out["cloud_cover"]=np.clip(out["cloud_cover"],0,100)
    rate=out.pop("rate");snow=out.pop("snowcat");rain=out.pop("raincat")
    if rate is not None:rate=np.maximum(rate,0)*3600
    # Missing analysis rates/categories stay missing, never fabricated as zero precipitation.
    def typed_rate(category):
        if rate is None or category is None:return None
        return np.where(np.isfinite(rate)&np.isfinite(category),np.where(category>.5,rate,0.),np.nan)
    out["snowfall"]=typed_rate(snow) # estimated cm/h at 10:1; not observed snowfall
    out["rain"]=typed_rate(rain)
    out["precipitation"]=rate
    out["wind_speed_10m"]=np.hypot(out["u"],out["v"])*3.6 if out["u"] is not None and out["v"] is not None else None
    del out["u"],out["v"]
    print(f"Decoded {run:%Y%m%d %HZ} +{step:03}: {NR}x{NC} from {origin}",flush=True)
    return out
def frame(run,step):
    errors=[]
    for origin in ORIGINS:
        try:return frame_from(run,step,origin)
        except (FileNotFoundError,requests.RequestException,ValueError,RuntimeError) as exc:errors.append(f"{origin}: {type(exc).__name__}: {exc}")
    raise RuntimeError(" | ".join(errors))

def available(run,step):
    for origin in ORIGINS:
        try:inventory(url(run,step,origin));return True
        except (FileNotFoundError,requests.RequestException,ValueError,RuntimeError):continue
    return False

def encode(a,scale):
    if a is None:a=np.full((NR,NC),np.nan,dtype=np.float32)
    b=np.full(a.shape,-32768,dtype="<i2");ok=np.isfinite(a)
    b[ok]=np.clip(np.rint(a[ok]*scale),-32767,32767).astype("<i2")
    return b
def choose_run():
    n=dt.datetime.now(UTC).replace(minute=0,second=0,microsecond=0)
    n=n.replace(hour=n.hour//6*6)
    for k in range(9):
        run=n-dt.timedelta(hours=6*k)
        if available(run,STEPS[-1] if os.getenv("ATLAS_BACKFILL")=="1" else 3):return run
    raise RuntimeError("No complete recent GFS cycle")
def main():
    steps=STEPS[:]
    archive=os.getenv("ATLAS_ARCHIVE_OFFSET") is not None or os.getenv("ATLAS_BACKFILL")=="1"
    run=dt.datetime.strptime(os.environ["ATLAS_RUN"],"%Y%m%d%H").replace(tzinfo=UTC) if os.getenv("ATLAS_RUN") else choose_run()
    if os.getenv("ATLAS_ARCHIVE_OFFSET") is not None:
        run-=dt.timedelta(hours=int(os.environ["ATLAS_ARCHIVE_OFFSET"]))
    if os.getenv("ATLAS_RUN"):
        run=dt.datetime.strptime(os.environ["ATLAS_RUN"],"%Y%m%d%H").replace(tzinfo=UTC);archive=True
    repair=os.getenv("ATLAS_REPAIR_RUN")
    if repair:
        run=dt.datetime.strptime(repair,"%Y%m%d%H").replace(tzinfo=UTC)
        current=ROOT/"gfs-long-meta.json"
        archive=current.exists() and json.loads(current.read_text()).get("run","")>run.strftime("%Y-%m-%dT%H:%M")
    key=run.strftime("%Y%m%d%H");latest=ROOT/(f"gfs-long-{key}.json" if archive else "gfs-long-latest.json")
    live_meta=ROOT/"gfs-long-meta.json"
    live=json.loads(live_meta.read_text()) if not archive and live_meta.exists() else None
    if live and live.get("run","")>run.strftime("%Y-%m-%dT%H:%M"):
        print("Keeping newer published cycle",live["run"],flush=True);return
    # Live cycles publish the earliest missing leads directly; do not probe dozens of unpublished late-hour files.
    if archive and not repair:
        for j in range(len(steps)-1,-1,-1):
            try:inventory(url(run,steps[j]));steps=steps[:j+1];break
            except FileNotFoundError:continue
    scales={"geopotential_500hPa":1,"temperature_2m":10,"temperature_850hPa":10,"pressure_msl":10,"cloud_cover":1,"snowfall":100,"rain":100,"precipitation":100,"snow_depth":1000,"wind_speed_10m":10}
    prior=ROOT/f"gfs-long-{key}.json"
    old=None;oldsteps=[]
    if prior.exists():
        candidate=json.loads(prior.read_text())
        prior_steps=candidate.get("steps",[])
        if candidate.get("run")==run.strftime("%Y-%m-%dT%H:%M") and candidate.get("schema")==2 and candidate.get("grid")==[LA,LO,STEP,NR,NC] and all(candidate.get("fields",{}).get(k,{}).get("scale")==v for k,v in scales.items()):
            oldsteps=prior_steps;old=candidate
    missing=[s for s in steps if s not in oldsteps]
    # Keep each live job short enough to publish partial progress before runner timeout.
    if not archive or repair:missing=missing[:(2 if not oldsteps else 12)]
    def safe_read(s):
        try:return s,frame(run,s)
        except (FileNotFoundError,requests.RequestException,ValueError,RuntimeError) as exc:
            print(f"Lead +{s} not ready: {type(exc).__name__}: {exc}",flush=True);return s,None
    with ThreadPoolExecutor(max_workers=8 if not archive or repair else 4) as pool:
        new={s:f for s,f in pool.map(safe_read,missing) if f is not None}
    if not archive and 3 not in oldsteps and 3 not in new:
        print("Waiting for the first verified lead; keeping existing data",flush=True);return
    if not new and old and latest.exists() and (ROOT/f"gfs-long-{key}-meta.json").exists():
        lm=ROOT/"gfs-long-meta.json"
        if not archive and (not lm.exists() or json.loads(lm.read_text()).get("run","")<old["run"]):
            latest.write_bytes(prior.read_bytes());lm.write_text(json.dumps({"run":old["run"],"steps":oldsteps,"at":old["at"],"grid":old["grid"]}))
        print("No new verified leads");return
    steps=sorted(set(oldsteps)|set(new))
    if not steps:raise ValueError("No available forecast lead")
    vals={}
    for k,scale in scales.items():
        previous=gzip.decompress(base64.b64decode(old["fields"][k]["b64"])) if old else b""
        stride=NR*NC*2
        if len(previous)!=len(oldsteps)*stride:raise ValueError("Bad prior grid length")
        chunks={s:previous[j*stride:(j+1)*stride] for j,s in enumerate(oldsteps)}
        chunks.update({s:encode(f.get(k),scale).tobytes() for s,f in new.items()})
        vals[k]={"scale":scale,"b64":base64.b64encode(gzip.compress(b"".join(chunks[s] for s in steps),compresslevel=3)).decode("ascii")}
    doc={"schema":2,"encoding":"gzip-int16-le","source":"NOAA/NCEP GFS pgrb2.0p25","model":"gfs_seamless","run":run.strftime("%Y-%m-%dT%H:%M"),"at":int(time.time()*1000),"grid":[LA,LO,STEP,NR,NC],"steps":steps,"fields":vals,"snowfall_note":"Estimated cm/h from precipitation rate, categorical snow and fixed 10:1 snow/water ratio; not native snowfall depth."}
    name=ROOT/f"gfs-long-{key}.json";tmp=name.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc,separators=(",",":")));os.replace(tmp,name)
    meta={"run":doc["run"],"steps":steps,"at":doc["at"],"grid":doc["grid"]}
    (ROOT/f"gfs-long-{key}-meta.json").write_text(json.dumps(meta))
    if not archive:
        tmp=latest.with_suffix(".tmp");tmp.write_bytes(name.read_bytes());os.replace(tmp,latest)
        (ROOT/"gfs-long-meta.json").write_text(json.dumps(meta))
    # Retain at least the last 48 hours (8 cycles); archived cycles never prune others.
    if not archive:
        for old in sorted((x for x in ROOT.glob("gfs-long-*.json") if re.fullmatch(r"gfs-long-\d{10}\.json",x.name)),reverse=True)[8:]:
            old.unlink();old.with_name(old.stem+"-meta.json").unlink(missing_ok=True)
    print("Published",key,len(steps),"steps",name.stat().st_size,"bytes",flush=True)
if __name__=="__main__":main()
