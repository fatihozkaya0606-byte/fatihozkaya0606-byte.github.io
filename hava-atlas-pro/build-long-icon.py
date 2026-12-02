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
ROOT=Path("hava-atlas-pro/raw"); ROOT.mkdir(parents=True,exist_ok=True)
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
def iframe(run,step,mapping):
    idx,count,uid=mapping
    def read(p):
        a,k=decode(bz2.decompress(get(iurl(run,step,p)).content),run,step)
        if a.size!=count or k.get("uuidOfHGrid")!=uid:raise ValueError("ICON field grid mismatch")
        return a[idx].reshape(NR,NC),k
    a={p:read(p) for p in ["t_2m","t","pmsl","clct","tot_prec","snow_gsp","snow_con","h_snow","u_10m","v_10m"]}
    return {"temperature_2m":a["t_2m"][0]-273.15,"temperature_850hPa":a["t"][0]-273.15,"pressure_msl":a["pmsl"][0]/100,"cloud_cover":cloud(*a["clct"]),"total_water":water(*a["tot_prec"]),"snow_water":water(*a["snow_gsp"])+water(*a["snow_con"]),"snow_depth":a["h_snow"][0],"wind_speed_10m":np.hypot(a["u_10m"][0],a["v_10m"][0])*3.6}
def choose(kind):
    n=dt.datetime.now(UTC).replace(minute=0,second=0,microsecond=0);n=n.replace(hour=n.hour//6*6)
    for i in range(8):
        run=n-dt.timedelta(hours=6*i)
        try:
            if kind=="ecmwf":eindex(run,STEPS[-1])
            else:
                if requests.head(iurl(run,STEPS[-1],"t_2m"),timeout=20).status_code!=200:continue
            return run
        except FileNotFoundError:continue
    raise ValueError("No complete cycle")
def encode(a,scale):
    b=np.full((NR,NC),-32768,dtype="<i2");ok=np.isfinite(a)
    b[ok]=np.clip(np.rint(a[ok]*scale),-32767,32767).astype("<i2");return b
def main(kind):
    run=choose(kind);key=run.strftime("%Y%m%d%H");latest=ROOT/(kind+"-long-latest.json")
    if latest.exists() and json.loads(latest.read_text()).get("run")==run.strftime("%Y-%m-%dT%H:%M"):return
    mapping=icoords(run) if kind=="icon" else None
    def read(s):
        a=eframe(run,s) if kind=="ecmwf" else iframe(run,s,mapping)
        for k in ("temperature_2m","pressure_msl","cloud_cover","total_water","snow_water"):
            if np.isfinite(a[k]).mean()<.99:raise ValueError("Missing "+k)
        print(kind,key,s,"decoded",flush=True);return a
    first=read(STEPS[0])
    with ThreadPoolExecutor(max_workers=4 if kind=="ecmwf" else 3) as pool:frames=[first]+list(pool.map(read,STEPS[1:]))
    prevtp=np.zeros((NR,NC));prevsf=np.zeros((NR,NC))
    for f in frames:
        tp=f.pop("total_water");sf=f.pop("snow_water")
        # Cumulative fields since initialization: interval differences, not instant amounts.
        if np.nanmin(tp-prevtp)<-.5 or np.nanmin(sf-prevsf)<-.5:raise ValueError("Unexpected accumulation reset")
        p=np.maximum(tp-prevtp,0)/3;s=np.maximum(sf-prevsf,0)/3
        prevtp=tp;prevsf=sf;f["precipitation"]=p;f["snowfall"]=s;f["rain"]=np.maximum(p-s,0)
    vals={k:{"scale":scale,"b64":base64.b64encode(gzip.compress(np.stack([encode(f[k],scale) for f in frames]).tobytes(),compresslevel=3)).decode("ascii")} for k,scale in SCALES.items()}
    doc={"schema":2,"encoding":"gzip-int16-le","source":"ECMWF IFS Open Data (CC BY 4.0)" if kind=="ecmwf" else "DWD ICON Global Open Data (native nearest sampling)","model":"ecmwf_ifs025" if kind=="ecmwf" else "icon_seamless","run":run.strftime("%Y-%m-%dT%H:%M"),"at":int(time.time()*1000),"grid":GRID,"steps":STEPS,"fields":vals,"snowfall_note":"3h mean estimated cm/h at 10:1 snow/water ratio"}
    for path in [ROOT/(kind+"-long-"+key+".json"),latest]:
        tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(doc,separators=(",",":")));os.replace(tmp,path)
    for old in sorted(ROOT.glob(kind+"-long-[0-9]*.json"),reverse=True)[4:]:old.unlink()
    (ROOT/(kind+"-long-meta.json")).write_text(json.dumps({"run":doc["run"],"steps":STEPS,"at":doc["at"],"grid":doc["grid"]}))
    print("Published",kind,key,len(STEPS),flush=True)
if __name__=="__main__":main(sys.argv[1])
