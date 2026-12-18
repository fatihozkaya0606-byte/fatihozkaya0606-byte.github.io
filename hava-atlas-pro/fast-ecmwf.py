#!/usr/bin/env python3
"""Early ECMWF IFS HRES surface frames via Open-Meteo AWS Open Data (CC BY 4.0).
No API key or paid API. Unavailable pressure levels are explicitly missing.
Native O1280 is sampled onto the existing Atlas regional grid, without inventing resolution.
"""
import argparse, base64, datetime as dt, gzip, json, os, time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from collections import OrderedDict
import numpy as np
import requests
from fsspec.spec import AbstractFileSystem
from omfiles import OmFileReader
from scipy.special import roots_legendre

UTC=dt.timezone.utc
BASE="https://openmeteo.s3.amazonaws.com/data_spatial/ecmwf_ifs"
ROOT=Path(os.getenv("ATLAS_RAW_DIR","hava-atlas-pro/raw"))
SOURCE="ECMWF IFS HRES 9 km via Open-Meteo AWS Open Data (CC BY 4.0)"
SCALES={"geopotential_500hPa":1,"temperature_2m":10,"temperature_850hPa":10,"pressure_msl":10,"cloud_cover":1,"snowfall":100,"rain":100,"precipitation":100,"snow_depth":1000,"wind_speed_10m":10}
GRIDS={"ecmwf-fast-tr-long":[31,22,.1,151,261],"ecmwf-fast-long":[29,-20,.25,173,273]}
VARIABLES={"temperature_2m":"°C","pressure_msl":"Pa","cloud_cover":"%","snow_depth":"m","wind_u_component_10m":"m/s","wind_v_component_10m":"m/s","precipitation":"mm","snowfall_water_equivalent":"mm"}
UNSUPPORTED={"temperature_850hPa","geopotential_500hPa"}

def session():
    s=requests.Session()
    s.verify=os.getenv("SSL_CERT_FILE") or True
    return s

class RangeFS(AbstractFileSystem):
    """HTTP range reader with a bounded per-file cache. Never download whole global files."""
    cachable=False
    def __init__(self):
        super().__init__()
        self.http=session();self.sizes={};self.blocks=OrderedDict()
    def size(self,path):
        if path not in self.sizes:
            r=self.http.head(path,timeout=(8,30));r.raise_for_status()
            self.sizes[path]=int(r.headers["Content-Length"])
        return self.sizes[path]
    def cat_file(self,path,start=None,end=None,**kw):
        if start is None:start=0
        size=self.size(path)
        if end is None:end=size
        if not 0<=start<=end<=size:raise IOError("Invalid OM range")
        if start==end:return b""
        block=1024*1024
        # Sequential compressed chunks are typically adjacent. One aligned request
        # saves hundreds of individual range reads without loading the globe.
        parts=[]
        for offset in range(start//block*block,end,block):
            key=(path,offset)
            if key not in self.blocks:
                last=min(size,offset+block)
                r=self.http.get(path,headers={"Range":f"bytes={offset}-{last-1}"},timeout=(8,35))
                r.raise_for_status()
                if r.status_code!=206 or len(r.content)!=last-offset or r.headers.get("Content-Range")!=f"bytes {offset}-{last-1}/{size}":
                    raise IOError("Unexpected OM byte range")
                self.blocks[key]=r.content
                if len(self.blocks)>32:self.blocks.popitem(last=False)
            self.blocks.move_to_end(key)
            parts.append(self.blocks[key][max(0,start-offset):min(block,end-offset)])
        return b"".join(parts)
    def close(self):self.http.close()

@lru_cache(maxsize=1)
def mappings():
    # ECMWF O1280: 2560 Gaussian latitude rows, north-to-south;
    # row counts 20,24,...,5136,...,24,20, longitudes start at Greenwich.
    n=1280
    lats=np.rad2deg(np.arcsin(roots_legendre(2*n)[0][::-1]))
    row_counts=20+4*np.minimum(np.arange(2*n),np.arange(2*n)[::-1])
    offsets=np.r_[0,np.cumsum(row_counts)]
    assert offsets[-1]==6599680
    out={}
    for prefix,(la,lo,step,nr,nc) in GRIDS.items():
        y=np.argmin(abs(lats[:,None]-(la+np.arange(nr)*step)[None,:]),axis=0)
        x=np.rint((lo+np.arange(nc)*step)[None,:]*row_counts[y,None]/360).astype(int)%row_counts[y,None]
        out[prefix]=offsets[y,None]+x
    start=min(int(i.min()) for i in out.values());end=max(int(i.max()) for i in out.values())+1
    return start,end,{p:i-start for p,i in out.items()}

def parse_time(s):return dt.datetime.fromisoformat(s.replace("Z","+00:00"))
def stamp(run):return run.strftime("%Y%m%d%H")
def runstr(run):return run.strftime("%Y-%m-%dT%H:%M")
def metadata():
    with session() as s:
        result={}
        for name in ("latest","in-progress"):
            try:
                r=s.get(f"{BASE}/{name}.json",timeout=(8,20));r.raise_for_status();m=r.json()
                run=parse_time(m["reference_time"])
                if run.hour not in (0,6,12,18) or run.minute or run>dt.datetime.now(UTC):continue
                if "O1280" not in m["crs_wkt"] or not set(VARIABLES)<=set(m["variables"]):continue
                leads={int((parse_time(t)-run).total_seconds()/3600) for t in m["valid_times"]}
                result[run]=result.get(run,set())|{h for h in leads if 0<=h<=360}
            except (requests.RequestException,ValueError,KeyError,TypeError) as e:
                print(name,type(e).__name__,flush=True)
        return result

def spatial_url(run,h):
    t=run+dt.timedelta(hours=h)
    return f"{BASE}/{run:%Y/%m/%d/%H}00Z/{t:%Y-%m-%dT%H%M}.om"

def native_frame(run,h,full=True,local=None):
    start,end,indices=mappings()
    fs=None
    try:
        if local:root=OmFileReader(str(local))
        else:
            fs=RangeFS();root=OmFileReader.from_fsspec(fs,spatial_url(run,h))
        with root:
            for key,value in (("forecast_reference_time",int(run.timestamp())),("valid_time",int((run+dt.timedelta(hours=h)).timestamp()))):
                if root.get_child_by_name(key).read_scalar()!=value:raise ValueError("OM run/valid time mismatch")
            if "O1280" not in root.get_child_by_name("crs_wkt").read_scalar():raise ValueError("Wrong OM grid")
            keys=VARIABLES if full else {"precipitation":"mm","snowfall_water_equivalent":"mm"}
            out={p:{} for p in GRIDS}
            for k,unit in keys.items():
                child=root.get_child_by_name(k)
                if child is None or tuple(child.shape)!=(1,6599680) or child.get_child_by_name("unit").read_scalar()!=unit:raise ValueError("Wrong OM variable/units: "+k)
                values=child.read_array((slice(0,1),slice(start,end)))[0]
                for p,idx in indices.items():
                    a=values[idx].astype(np.float32)
                    if np.isfinite(a).mean()<.99:raise ValueError("Missing surface data: "+k)
                    out[p][k]=a
            return out
    finally:
        if fs:fs.close()

def intervals(lead):
    # Native IFS spatial files contain backward sums: hourly through 90,
    # 3-hourly through 144, 6-hourly thereafter.
    if lead<=90:return [lead-2,lead-1,lead]
    return [lead]

def fields(frames,p,lead):
    last=frames[-1][p];delta=3 if lead<=144 else 6
    # Forecast snow water equivalent in mm -> estimated fresh snow cm
    # using the existing Atlas 10:1 ratio; do not conflate snow depth.
    total=np.sum([f[p]["precipitation"] for f in frames],axis=0)
    snow=np.sum([f[p]["snowfall_water_equivalent"] for f in frames],axis=0)
    if np.nanmin(total)<-.01 or np.nanmin(snow)<-.01 or np.nanmax(snow-total)>1:raise ValueError("Invalid precipitation/snow sums")
    total=np.maximum(total,0)/delta;snow=np.maximum(snow,0)/delta
    empty=np.full(last["temperature_2m"].shape,np.nan,np.float32)
    return {"temperature_2m":last["temperature_2m"],"temperature_850hPa":empty,"geopotential_500hPa":empty,"pressure_msl":last["pressure_msl"]/100,"cloud_cover":last["cloud_cover"],"snowfall":snow,"rain":np.maximum(total-snow,0),"precipitation":total,"snow_depth":last["snow_depth"],"wind_speed_10m":np.hypot(last["wind_u_component_10m"],last["wind_v_component_10m"])*3.6}

def encode(a,scale):
    v=np.full(a.shape,-32768,dtype="<i2");mask=np.isfinite(a)
    v[mask]=np.clip(np.rint(a[mask]*scale),-32767,32767).astype("<i2")
    return {"scale":scale,"b64":base64.b64encode(gzip.compress(v.tobytes(),compresslevel=3,mtime=0)).decode("ascii")}

def atomic(path,obj):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,separators=(",",":")))
    os.replace(tmp,path)

def existing(prefix,run,root):
    path=root/f"{prefix}-{stamp(run)}-meta.json"
    try:
        m=json.loads(path.read_text())
        if m["run"]!=runstr(run) or m["grid"]!=GRIDS[prefix] or not m["surface_only"]:return set()
        return {h for h in m["steps"] if (root/f"{prefix}-{stamp(run)}-frame-{h:03d}.json").is_file() and (root/f"{prefix}-{stamp(run)}-frame-{h:03d}.json").stat().st_size>0}
    except (OSError,ValueError,KeyError,TypeError):return set()

def save(run,lead,frames,root):
    root.mkdir(parents=True,exist_ok=True)
    now=int(time.time()*1000)
    for p,grid in GRIDS.items():
        ready=existing(p,run,root)
        if lead in ready:continue
        a=fields(frames,p,lead)
        doc={"schema":2,"encoding":"gzip-int16-le","source":SOURCE,"model":"ecmwf_ifs025","run":runstr(run),"at":now,"grid":grid,"steps":[lead],"surface_only":True,"fields":{k:encode(a[k],scale) for k,scale in SCALES.items()},"snowfall_note":"Estimated cm/h at 10:1, native interval sums"}
        atomic(root/f"{p}-{stamp(run)}-frame-{lead:03d}.json",doc)
        meta={"run":runstr(run),"steps":sorted(ready|{lead}),"at":now,"grid":grid,"frame_schema":1,"surface_only":True,"source":SOURCE}
        atomic(root/f"{p}-{stamp(run)}-meta.json",meta)
        latest=root/f"{p}-meta.json"
        try:old=json.loads(latest.read_text())
        except (OSError,ValueError):old={}
        if old.get("run","")<=meta["run"]:atomic(latest,meta)
    print("Verified fast ECMWF",stamp(run),lead,flush=True)

def candidates(leads,run,root):
    expected=list(range(3,145,3))+([] if run.hour in (6,18) else list(range(150,361,6)))
    done=set.intersection(*(existing(p,run,root) for p in GRIDS))
    # Do not advertise gaps: accumulation, snow depth and play order depend on complete intervals.
    for h in expected:
        if h in done:continue
        if not set(intervals(h))<=leads:break
        yield h

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--batch",type=int,default=3);ap.add_argument("--root",type=Path,default=ROOT);ap.add_argument("--run")
    args=ap.parse_args();available=metadata()
    for run,leads in sorted(available.items(),reverse=True):
        if args.run and stamp(run)!=args.run:continue
        batch=list(candidates(leads,run,args.root))[:max(1,min(args.batch,12))]
        if not batch:continue
        def process(h):
            steps=intervals(h)
            with ThreadPoolExecutor(max_workers=3) as pool:
                frames=list(pool.map(lambda t:native_frame(run,t,t==h),steps))
            return h,frames
        # Ordered publishing: an interval failure aborts, preserving prior verified frames.
        with ThreadPoolExecutor(max_workers=2) as pool:
            for h,frames in pool.map(process,batch):save(run,h,frames,args.root)
        # Keep the same bounded recent history as the existing publishers.
        for prefix in GRIDS:
            metas=sorted(args.root.glob(f"{prefix}-??????????-meta.json"),reverse=True)
            for old in metas[8:]:
                old_stamp=old.name[len(prefix)+1:len(prefix)+11]
                for f in args.root.glob(f"{prefix}-{old_stamp}-frame-*.json"):f.unlink(missing_ok=True)
                old.unlink(missing_ok=True)
        return
    print("No new complete source intervals",flush=True)

if __name__=="__main__":main()
