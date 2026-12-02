"""Publish independent official ECMWF IFS and DWD ICON forecasts in the Atlas schema.
ICON native grid is sampled at nearest native cell on a 0.25 degree display grid.
Snowfall is estimated from water equivalent at 10:1; rates are three-hour means.
"""
import gzip, base64, bz2, datetime as dt, json, os, re, sys, time, uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin
import requests
import numpy as np
from scipy.spatial import cKDTree
from eccodes import codes_new_from_message, codes_get, codes_get_values, codes_release
UTC=dt.timezone.utc
ROOT=Path(os.getenv("ATLAS_RAW_DIR","hava-atlas-pro/raw")); ROOT.mkdir(parents=True,exist_ok=True)
GRID=[29,-20,.25,173,273]; LA,LO,STEP,NR,NC=GRID
LAT=LA+np.arange(NR)*STEP; LON=LO+np.arange(NC)*STEP
STEPS=list(range(3,181,3))
SCALES={"temperature_2m":10,"temperature_850hPa":10,"pressure_msl":10,"cloud_cover":1,"snowfall":100,"rain":100,"precipitation":100,"snow_depth":1000,"wind_speed_10m":10}
def get(u,headers=None):
    for n in range(3):
        try:
            r=requests.get(u,headers=headers,timeout=(20,120))
            if r.status_code==404:raise FileNotFoundError(u)
            r.raise_for_status()
            if headers and r.status_code!=206:raise ValueError("Range not supported")
            return r
        except FileNotFoundError:raise
        except (requests.RequestException,ValueError):
            if n==2:raise
            time.sleep(2**n)
def decode(msg,run=None,step=None):
    if not msg.startswith(b"GRIB"):raise ValueError("Not GRIB")
    g=codes_new_from_message(msg)
    try:
        a=np.asarray(codes_get_values(g),dtype=np.float32);a[~np.isfinite(a)|(np.abs(a)>1e9)]=np.nan
        keys={}
        for k in ["Ni","Nj","latitudeOfFirstGridPointInDegrees","longitudeOfFirstGridPointInDegrees","iDirectionIncrementInDegrees","jDirectionIncrementInDegrees","jScansPositively","iScansNegatively","jPointsAreConsecutive","uuidOfHGrid","units","dataDate","dataTime","endStep","startStep"]:
            try:keys[k]=codes_get(g,k)
            except Exception:pass
        if run is not None and (int(keys.get("dataDate",-1))!=int(run.strftime("%Y%m%d")) or int(keys.get("dataTime",-1))!=run.hour*100 or int(keys.get("endStep",-1))!=step):raise ValueError("Unexpected run or lead")
        return a,keys
    finally:codes_release(g)
def regular(a,k):
    if int(k.get("Ni",0))!=1440 or int(k.get("Nj",0))!=721 or abs(float(k["iDirectionIncrementInDegrees"])-.25)>1e-6 or abs(float(k["jDirectionIncrementInDegrees"])-.25)>1e-6 or int(k.get("jPointsAreConsecutive",1)):raise ValueError("Unexpected ECMWF grid")
    firstlat=float(k["latitudeOfFirstGridPointInDegrees"]);firstlon=float(k["longitudeOfFirstGridPointInDegrees"])
    yi=np.rint((LAT-firstlat)/(.25 if k["jScansPositively"] else -.25)).astype(int)
    xi=np.rint((LON-firstlon)/(-.25 if k["iScansNegatively"] else .25)).astype(int)%1440
    if yi.min()<0 or yi.max()>=721:raise ValueError("Invalid latitude index")
    return a.reshape(721,1440)[np.ix_(yi,xi)].copy()
def water(a,k):
    u=str(k.get("units","")).lower().strip()
    if u in ("m","m of water equivalent"):return a*1000
    if "kg" in u or u=="mm":return a
    raise ValueError("Unknown precipitation units "+u)
def cloud(a,k):
    if str(k.get("units","")).strip()=="%":return np.clip(a,0,100)
    if np.nanmax(a)<=1.001:return np.clip(a*100,0,100)
    return np.clip(a,0,100)
def eurl(run,step):
    return f"https://data.ecmwf.int/forecasts/{run:%Y%m%d}/{run:%H}z/ifs/0p25/oper/{run:%Y%m%d%H}0000-{step}h-oper-fc.grib2"
def eindex(run,step):
    return [json.loads(l) for l in get(eurl(run,step).replace(".grib2",".index")).text.splitlines() if l.strip()]
def efield(run,step,rows,p,level=None):
    r=next((x for x in rows if x.get("param")==p and (level is None and x.get("levtype")=="sfc" or level is not None and str(x.get("levelist"))==str(level) and x.get("levtype")=="pl")),None)
    if r is None:raise ValueError("Missing ECMWF "+p)
    o=int(r["_offset"]);n=int(r["_length"])
    a,k=decode(get(eurl(run,step),{"Range":f"bytes={o}-{o+n-1}"}).content,run,step)
    return regular(a,k),k
def eframe(run,step):
    rows=eindex(run,step)
    a={p:efield(run,step,rows,p,l) for p,l in [("2t",None),("t",850),("msl",None),("tcc",None),("tp",None),("sf",None),("sd",None),("rsn",None),("10u",None),("10v",None)]}
    out={"temperature_2m":a["2t"][0]-273.15,"temperature_850hPa":a["t"][0]-273.15,"pressure_msl":a["msl"][0]/100,"cloud_cover":cloud(*a["tcc"]),"total_water":water(*a["tp"]),"snow_water":water(*a["sf"]),"wind_speed_10m":np.hypot(a["10u"][0],a["10v"][0])*3.6}
    sd=water(*a["sd"]);density=a["rsn"][0]
    out["snow_depth"]=np.where(sd<=0,0,np.where(density>0,sd/np.maximum(density,1),np.nan))
    return out
DWD="https://opendata.dwd.de/weather/nwp/icon/grib/"
def iurl(run,step,p):
    kind="pressure-level" if p=="t" else "single-level"
    lev="_850" if p=="t" else ""
    return f"{DWD}{run:%H}/{p}/icon_global_icosahedral_{kind}_{run:%Y%m%d%H}_{step:03}{lev}_{p.upper()}.grib2.bz2"
def icoord(run,p):
    root=f"{DWD}{run:%H}/{p}/"
    files=re.findall(r'href="([^"]+\.grib2\.bz2)"',get(root).text)
    if not files:raise ValueError("Missing ICON coordinate "+p)
    a,k=decode(bz2.decompress(get(urljoin(root,files[-1])).content))
    return a,k
def icoords(run):
    lat,kl=icoord(run,"clat");lon,ko=icoord(run,"clon")
    if lat.size!=lon.size or lat.size<1000000:raise ValueError("Wrong native ICON grid")
    uid=kl.get("uuidOfHGrid"); other=ko.get("uuidOfHGrid")
    if not uid or uid!=other:raise ValueError("Coordinate grid UUID mismatch")
    if np.nanmax(np.abs(lat))<=np.pi/2+.01:lat=np.rad2deg(lat)
    if np.nanmax(np.abs(lon))<=np.pi+.01:lon=np.rad2deg(lon)
    lon=(lon+180)%360-180
    if np.nanmax(np.abs(lat))>90.01 or np.nanmax(np.abs(lat))<80:raise ValueError("Bad ICON coordinates")
    ids=np.flatnonzero((lat>=27)&(lat<=74)&(lon>=-22)&(lon<=50))
    def xyz(a,b):
        a=np.deg2rad(a);b=np.deg2rad(b)
        return np.stack([np.cos(a)*np.cos(b),np.cos(a)*np.sin(b),np.sin(a)],axis=-1)
    yy,xx=np.meshgrid(LAT,LON,indexing="ij")
    dist,idx=cKDTree(xyz(lat[ids],lon[ids])).query(xyz(yy.ravel(),xx.ravel()))
    if dist.max()>.005:raise ValueError("ICON target grid uncovered")
    return ids[idx],lat.size,uid
def icon_field_reader(run,step,mapping):
    idx,count,uid=mapping
    def read(p):
        a,k=decode(bz2.decompress(get(iurl(run,step,p)).content),run,step)
        if a.size!=count or k.get("uuidOfHGrid")!=uid:raise ValueError("ICON field grid mismatch")
        return a[idx].reshape(NR,NC),k
    return read
def iframe(run,step,mapping):
    read=icon_field_reader(run,step,mapping)
    a={p:read(p) for p in ["t_2m","t","pmsl","clct","tot_prec","snow_gsp","snow_con","h_snow","u_10m","v_10m"]}
    return {"temperature_2m":a["t_2m"][0]-273.15,"temperature_850hPa":a["t"][0]-273.15,"pressure_msl":a["pmsl"][0]/100,"cloud_cover":cloud(*a["clct"]),"total_water":water(*a["tot_prec"]),"snow_water":water(*a["snow_gsp"])+water(*a["snow_con"]),"snow_depth":a["h_snow"][0],"wind_speed_10m":np.hypot(a["u_10m"][0],a["v_10m"][0])*3.6}
def previous_icon_totals(run,step,mapping):
    read=icon_field_reader(run,step,mapping)
    return {"total_water":water(*read("tot_prec")),"snow_water":water(*read("snow_gsp"))+water(*read("snow_con"))}
def choose(kind):
    n=dt.datetime.now(UTC).replace(minute=0,second=0,microsecond=0);n=n.replace(hour=n.hour//6*6)
    for i in range(8):
        run=n-dt.timedelta(hours=6*i)
        try:
            if kind=="ecmwf":eindex(run,STEPS[-1])
            else:
                if requests.head(iurl(run,STEPS[0],"t_2m"),timeout=10).status_code!=200:continue
            return run
        except (FileNotFoundError,requests.RequestException):continue
    raise ValueError("No available cycle")
def encode(a,scale):
    b=np.full((NR,NC),-32768,dtype="<i2");ok=np.isfinite(a)
    b[ok]=np.clip(np.rint(a[ok]*scale),-32767,32767).astype("<i2");return b
def main(kind):
    run=choose(kind);key=run.strftime("%Y%m%d%H");latest=ROOT/(kind+"-long-latest.json")
    if kind!="icon":raise ValueError("This builder publishes DWD ICON Global")
    prefix=kind+"-long"
    name=ROOT/(prefix+"-"+key+".json")
    lm=ROOT/(prefix+"-meta.json")
    active=json.loads(lm.read_text()) if lm.exists() else None
    stamp=run.strftime("%Y-%m-%dT%H:%M")
    if active and active["run"]>stamp:return
    wanted=[s for s in STEPS if s<=(120 if run.hour in (6,18) else 180)]
    old=json.loads(name.read_text()) if name.exists() else None
    if old and (old.get("run")!=stamp or old.get("grid")!=GRID or old.get("schema")!=2 or any(old.get("fields",{}).get(k,{}).get("scale")!=v for k,v in SCALES.items())):
        raise ValueError("Incompatible archive")
    existing=old["steps"] if old else []
    missing=[s for s in wanted if s not in existing]
    steps_to_read=[]
    for s in missing[:(1 if not existing else 3)]:
        try:
            if requests.head(iurl(run,s,"t_2m"),timeout=8).status_code==200:steps_to_read.append(s)
        except requests.RequestException:continue
    new={}
    if steps_to_read:
        mapping=icoords(run)
        def safe(s):
            try:
                cur=iframe(run,s,mapping)
                prev=previous_icon_totals(run,s-3,mapping) if s>3 else {"total_water":0,"snow_water":0}
                for k in ("temperature_2m","pressure_msl","cloud_cover","total_water","snow_water"):
                    if np.isfinite(cur[k]).mean()<.99:raise ValueError("Missing "+k)
                tp=cur.pop("total_water")-prev["total_water"]
                sf=cur.pop("snow_water")-prev["snow_water"]
                if not np.isfinite(tp).any() or not np.isfinite(sf).any() or np.nanmin(tp)<-.5 or np.nanmin(sf)<-.5:raise ValueError("Invalid accumulated precipitation")
                cur.update(precipitation=np.maximum(tp,0)/3,snowfall=np.maximum(sf,0)/3)
                cur["rain"]=np.maximum(cur["precipitation"]-cur["snowfall"],0)
                return s,cur
            except (ValueError,RuntimeError,FileNotFoundError,requests.RequestException) as exc:
                print("ICON lead waiting",s,type(exc).__name__,str(exc)[:160],flush=True);return s,None
        with ThreadPoolExecutor(max_workers=3) as pool:new={s:f for s,f in pool.map(safe,steps_to_read) if f is not None}
    if 3 not in existing and 3 not in new:
        print("Waiting for verified ICON +3; leaving last valid run in place",flush=True);return
    meta_path=ROOT/(prefix+"-"+key+"-meta.json")
    def atomic(path,doc):
        tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(doc,separators=(",",":")));os.replace(tmp,path)
    if not new:
        doc=old
    else:
        steps=sorted(set(existing)|set(new))
        fields={}
        for k,scale in SCALES.items():
            size=NR*NC*2
            buf=gzip.decompress(base64.b64decode(old["fields"][k]["b64"])) if old else b""
            if len(buf)!=len(existing)*size:raise ValueError("Invalid archive length")
            chunks={s:buf[j*size:(j+1)*size] for j,s in enumerate(existing)}
            chunks.update({s:encode(f[k],scale).tobytes() for s,f in new.items()})
            fields[k]={"scale":scale,"b64":base64.b64encode(gzip.compress(b"".join(chunks[s] for s in steps),compresslevel=3)).decode("ascii")}
        doc={"schema":2,"encoding":"gzip-int16-le","source":"DWD ICON Global Open Data (native nearest sampling)","model":"icon_seamless","run":stamp,"at":int(time.time()*1000),"grid":GRID,"steps":steps,"fields":fields,"snowfall_note":"3h mean estimated cm/h at 10:1 snow/water ratio"}
        atomic(name,doc)
    meta={k:doc[k] for k in ("run","at","grid","steps")}
    if new or not meta_path.exists():atomic(meta_path,meta)
    if not active or active["run"]<stamp or new or not latest.exists():
        atomic(latest,doc);atomic(lm,meta)
    if new:
        for prior in sorted((p for p in ROOT.glob(prefix+"-[0-9]*.json") if len(p.stem)==len(prefix)+11),reverse=True)[8:]:
            prior.unlink();prior.with_name(prior.stem+"-meta.json").unlink(missing_ok=True)
    print("Verified ICON",key,len(doc["steps"]),"steps",flush=True)

if __name__=="__main__":main(sys.argv[1])
