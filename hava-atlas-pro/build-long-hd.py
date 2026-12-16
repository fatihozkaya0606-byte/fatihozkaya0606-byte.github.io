"""Publish independent official ECMWF IFS and DWD ICON forecasts in the Atlas schema.
ICON native grid is sampled at nearest native cell on a 0.25 degree display grid.
Snowfall is estimated from water equivalent at 10:1; rates are three-hour means.
"""
import base64, gzip, bz2, datetime as dt, json, os, re, sys, time, uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from threading import local
from urllib.parse import urljoin
import requests
import numpy as np
from scipy.spatial import cKDTree
from eccodes import codes_new_from_message, codes_get, codes_get_values, codes_release
UTC=dt.timezone.utc
ROOT=Path(os.getenv("ATLAS_RAW_DIR","hava-atlas-pro/raw")); ROOT.mkdir(parents=True,exist_ok=True)
KIND=sys.argv[1]
EU=len(sys.argv)>2 and sys.argv[2]=='europe'
EARLY=KIND=='ecmwf' and os.getenv('ATLAS_ECMWF_EARLY')=='1'
GRID=([29,-20,.25,173,273] if EARLY else [29,-20,.2,216,341] if EU else [31,22,.1,151,261]) if KIND=='ecmwf' else [31,22,.0625,241,417]
PREFIX=KIND+('-early-long' if EARLY else '-europe-long' if EU else '-hd-long')
LA,LO,STEP,NR,NC=GRID
LAT=LA+np.arange(NR)*STEP; LON=LO+np.arange(NC)*STEP
STEPS=(list(range(3,145,3))+list(range(150,361,6))) if KIND=='ecmwf' else list(range(3,121,3))
SCALES={"geopotential_500hPa":1,"temperature_2m":10,"temperature_850hPa":10,"pressure_msl":10,"cloud_cover":1,"snowfall":100,"rain":100,"precipitation":100,"snow_depth":1000,"wind_speed_10m":10}
_HTTP=local()
def http_get(url,**kw):
    # Reuse TCP/TLS connections inside each bounded worker.
    if not hasattr(_HTTP,'session'):_HTTP.session=requests.Session()
    return _HTTP.session.get(url,**kw)
def get(u,headers=None):
    for n in range(3):
        try:
            r=http_get(access_url(u),headers=headers,timeout=(10,60))
            if r.status_code==404:raise FileNotFoundError(u)
            r.raise_for_status()
            if headers and r.status_code!=206:raise ValueError("Range not supported")
            return r
        except FileNotFoundError:raise
        except (requests.RequestException,ValueError):
            if n==2:raise RuntimeError("GRIB source read failed") from None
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
    inc=.25 if EARLY else .1;ni,nj=round(360/inc),round(180/inc)+1
    if int(k.get('Ni',0))!=ni or int(k.get('Nj',0))!=nj or abs(float(k['iDirectionIncrementInDegrees'])-inc)>1e-6 or abs(float(k['jDirectionIncrementInDegrees'])-inc)>1e-6 or int(k.get('jPointsAreConsecutive',1)):raise ValueError('Unexpected ECMWF grid')
    firstlat=float(k["latitudeOfFirstGridPointInDegrees"]);firstlon=float(k["longitudeOfFirstGridPointInDegrees"])
    yi=np.rint((LAT-firstlat)/(inc if k['jScansPositively'] else -inc)).astype(int)
    xi=np.rint((LON-firstlon)/(-inc if k['iScansNegatively'] else inc)).astype(int)%ni
    if yi.min()<0 or yi.max()>=nj:raise ValueError("Invalid latitude index")
    return a.reshape(nj,ni)[np.ix_(yi,xi)].copy()
def water(a,k):
    u=str(k.get("units","")).lower().strip()
    if u in ("m","m of water equivalent"):return a*1000
    if "kg" in u or u=="mm":return a
    raise ValueError("Unknown precipitation units "+u)
def cloud(a,k):
    if str(k.get("units","")).strip()=="%":return np.clip(a,0,100)
    if np.nanmax(a)<=1.001:return np.clip(a*100,0,100)
    return np.clip(a,0,100)
ECMWF_ORIGINS=(
    "https://data.ecmwf.int/forecasts",
    "https://storage.googleapis.com/ecmwf-open-data",
    "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com",
    "https://data.ecmwf.int/s3/opendata",
    "https://ai4edataeuwest.blob.core.windows.net/ecmwf",
)
_AZURE_TOKEN=None
_AZURE_AT=0
def access_url(url):
    global _AZURE_TOKEN,_AZURE_AT
    if not url.startswith("https://ai4edataeuwest.blob.core.windows.net/ecmwf/"):return url
    if _AZURE_TOKEN is None or time.time()-_AZURE_AT>900:
        r=requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/ai4edataeuwest/ecmwf",timeout=(3,8))
        r.raise_for_status();_AZURE_TOKEN=r.json()["token"].lstrip("?");_AZURE_AT=time.time()
    return url+"?"+_AZURE_TOKEN
def eurl(run,step,level='sfc',origin=None,stream='oper'):
    origin=origin or ECMWF_ORIGINS[0]
    resol='0p25' if EARLY else '0p1';suffix='' if EARLY else '-'+level
    return f'{origin}/{run:%Y%m%d}/{run:%H}z/ifs/{resol}/{stream}/{run:%Y%m%d%H}0000-{step}h-{stream}-fc{suffix}.grib2'
@lru_cache(maxsize=64)
def eindex(run,step,level='sfc',excluded=()):
    streams=('oper',) if run>=dt.datetime(2026,5,13,tzinfo=UTC) else (('scda','oper') if run.hour in (6,18) else ('oper',))
    failed=[]
    for origin in ECMWF_ORIGINS:
        if origin in excluded:continue
        for stream in streams:
            u=eurl(run,step,level,origin,stream)
            try:
                r=http_get(access_url(u.removesuffix('.grib2')+'.index'),timeout=(3,8))
                if r.status_code==404:continue
                r.raise_for_status()
                rows=[json.loads(l) for l in r.text.splitlines() if l.strip()]
                if not rows or not all(isinstance(row,dict) and '_offset' in row and '_length' in row for row in rows):
                    raise ValueError("Invalid ECMWF field index")
                return [{**row,"_atlas_url":u} for row in rows]
            except (requests.RequestException,ValueError,KeyError) as exc:failed.append(f'{origin}: {type(exc).__name__}')
    if failed:print("ECMWF index mirrors unavailable:",", ".join(failed),flush=True)
    raise FileNotFoundError(f'ECMWF {run:%Y%m%d %HZ} +{step:03} {level} index unavailable')
def efield(run,step,rows,p,level=None):
    r=next((x for x in rows if x.get("param")==p and (level is None and x.get("levtype")=="sfc" or level is not None and str(x.get("levelist"))==str(level) and x.get("levtype")=="pl")),None)
    if r is None and p=="gh":return efield(run,step,rows,"z",level)
    if r is None:raise ValueError("Missing ECMWF "+p)
    # An available index is not proof that its GRIB byte ranges are readable.
    # Re-read the alternate mirror's own index so offsets are never reused across mirrors.
    excluded=[]
    while True:
        origin=next((x for x in ECMWF_ORIGINS if r['_atlas_url'].startswith(x+'/')),None)
        try:
            o=int(r["_offset"]);n=int(r["_length"])
            a,k=decode(get(r['_atlas_url'],{"Range":f"bytes={o}-{o+n-1}"}).content,run,step)
            a=regular(a,k)
            if p=="z":a=a/9.80665
            return a,k
        except (FileNotFoundError,RuntimeError,ValueError,requests.RequestException) as exc:
            if origin is None or origin in excluded:raise
            excluded.append(origin)
            print("ECMWF field mirror failed",run.isoformat(),step,p,origin,type(exc).__name__,flush=True)
            alternate=eindex(run,step,'pl' if level is not None else 'sfc',tuple(excluded))
            r=next((x for x in alternate if x.get("param")==p and (level is None and x.get("levtype")=="sfc" or level is not None and str(x.get("levelist"))==str(level) and x.get("levtype")=="pl")),None)
            if r is None:raise ValueError("Missing ECMWF field on alternate mirror: "+p) from exc
def eframe(run,step):
    rows=eindex(run,step)+(eindex(run,step,'pl') if not EARLY else [])
    params=[('2t',None),('t',850),('gh',500),('msl',None),('tcc',None),('tp',None),('sf',None),('10u',None),('10v',None),('sd',None),('rsn',None)]
    def read_param(q):
        try:return efield(run,step,rows,*q)
        except ValueError:
            if q[0] in ('sd','rsn'):return None
            raise
    # Bound concurrent GRIB range reads to avoid serial transfer latency.
    with ThreadPoolExecutor(max_workers=3) as pool:
        a=dict(zip((p for p,l in params),pool.map(read_param,params)))
    out={"geopotential_500hPa":a["gh"][0],"temperature_2m":a["2t"][0]-273.15,"temperature_850hPa":a["t"][0]-273.15,"pressure_msl":a["msl"][0]/100,"cloud_cover":cloud(*a["tcc"]),"total_water":water(*a["tp"]),"snow_water":water(*a["sf"]),"wind_speed_10m":np.hypot(a["10u"][0],a["10v"][0])*3.6}
    if a["sd"] is not None and a["rsn"] is not None:
        sd=water(*a["sd"]);density=a["rsn"][0]
        out["snow_depth"]=np.where(sd<=0,0,np.where(density>0,sd/np.maximum(density,1),np.nan))
    else:out["snow_depth"]=np.full((NR,NC),np.nan,dtype=np.float32)
    return out
DWD="https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/"
def iurl(run,step,p):
    level="/lvt1/100/lv1/85000" if p=="t" else ""
    return f"{DWD}{p.upper()}{level}/r/{run:%Y-%m-%dT%H}%3A00/s/PT{step:03}H00M.grib2"
def icoord(run,p):
    for t in [run,dt.datetime(1,1,1,tzinfo=UTC)]:
        try:return decode(get(iurl(t,0,p)).content)
        except FileNotFoundError:continue
    raise ValueError("Missing ICON native coordinates "+p)
def icoords(run):
    lat,kl=icoord(run,"clat");lon,ko=icoord(run,"clon")
    if lat.size!=lon.size or lat.size<600000:raise ValueError("Wrong native ICON-EU grid")
    uid=kl.get("uuidOfHGrid");other=ko.get("uuidOfHGrid")
    if not uid or uid!=other:raise ValueError("Coordinate grid UUID mismatch")
    if "rad" in str(kl.get("units","")).lower() or np.nanmax(np.abs(lat))<=np.pi/2+.01:lat=np.rad2deg(lat)
    if "rad" in str(ko.get("units","")).lower() or np.nanmax(np.abs(lon))<=np.pi+.01:lon=np.rad2deg(lon)
    lon=(lon+180)%360-180
    if np.nanmax(np.abs(lat))>90.01 or np.nanmax(lat)<65:raise ValueError("Bad ICON-EU coordinates")
    ids=np.flatnonzero((lat>=29)&(lat<=48)&(lon>=20)&(lon<=50))
    def xyz(a,b):
        a=np.deg2rad(a);b=np.deg2rad(b)
        return np.stack([np.cos(a)*np.cos(b),np.cos(a)*np.sin(b),np.sin(a)],axis=-1)
    yy,xx=np.meshgrid(LAT,LON,indexing="ij")
    dist,idx=cKDTree(xyz(lat[ids],lon[ids])).query(xyz(yy.ravel(),xx.ravel()))
    return ids[idx],lat.size,uid,dist.reshape(NR,NC)
def iframe(run,step,mapping):
    idx,count,uid,dist=mapping
    def read(p):
        a,k=decode(get(iurl(run,step,p)).content,run,step)
        if a.size!=count or k.get("uuidOfHGrid")!=uid:raise ValueError("ICON field grid mismatch")
        out=a[idx].reshape(NR,NC).copy();out[dist>.0018]=np.nan
        return out,k
    a={p:read(p) for p in ["t_2m","t","pmsl","clct","tot_prec","snow_gsp","snow_con","h_snow","u_10m","v_10m"]}
    return {"geopotential_500hPa":np.full((NR,NC),np.nan),"temperature_2m":a["t_2m"][0]-273.15,"temperature_850hPa":a["t"][0]-273.15,"pressure_msl":a["pmsl"][0]/100,"cloud_cover":cloud(*a["clct"]),"total_water":water(*a["tot_prec"]),"snow_water":water(*a["snow_gsp"])+water(*a["snow_con"]),"snow_depth":a["h_snow"][0],"wind_speed_10m":np.hypot(a["u_10m"][0],a["v_10m"][0])*3.6}
def choose(kind):
    n=dt.datetime.now(UTC).replace(minute=0,second=0,microsecond=0);n=n.replace(hour=n.hour//6*6)
    for i in range(8):
        run=n-dt.timedelta(hours=6*i)
        if kind=="icon" and run.hour not in (0,12):continue
        if kind=="ecmwf" and os.getenv("ATLAS_ECMWF_HOUR"):
            if run.hour!=int(os.environ["ATLAS_ECMWF_HOUR"]):continue
            if os.getenv("ATLAS_EXACT_DATE") and run.strftime("%Y%m%d")!=os.environ["ATLAS_EXACT_DATE"]:continue
        try:
            if kind=="ecmwf":
                lead=(90 if run.hour in (6,18) else STEPS[-1]) if os.getenv("ATLAS_BACKFILL")=="1" else 3
                eindex(run,lead)
                if not EARLY:eindex(run,lead,"pl")
            else:
                if requests.head(iurl(run,STEPS[-1],"t_2m"),timeout=20).status_code!=200:continue
            return run
        except FileNotFoundError:continue
    raise ValueError("No complete cycle")
def encode(a,scale):
    b=np.full((NR,NC),-32768,dtype="<i2");ok=np.isfinite(a)
    b[ok]=np.clip(np.rint(a[ok]*scale),-32767,32767).astype("<i2");return b
def ensure_ecmwf_frames(doc):
    # Each independently decodable lead is immutable for a given run/grid.
    # Existing leads are not regenerated; metadata advertises frames only after
    # the files are written. Full archives remain available for older APKs.
    key=doc['run'].replace('-','').replace('T','').replace(':','')[:10]
    paths={s:ROOT/f"{PREFIX}-{key}-frame-{s:03d}.json" for s in doc['steps']}
    missing=[(i,s) for i,s in enumerate(doc['steps']) if not paths[s].exists()]
    if missing:
        size=doc['grid'][3]*doc['grid'][4]*2
        fields={k:(x['scale'],gzip.decompress(base64.b64decode(x['b64']))) for k,x in doc['fields'].items()}
        for k,(scale,buf) in fields.items():
            if len(buf)!=size*len(doc['steps']):raise ValueError("Invalid frame archive")
        header={k:v for k,v in doc.items() if k not in ('fields','steps')}
        for i,s in missing:
            frame={**header,'steps':[s],'fields':{k:{'scale':scale,'b64':base64.b64encode(gzip.compress(buf[i*size:(i+1)*size],compresslevel=3)).decode('ascii')} for k,(scale,buf) in fields.items()}}
            path=paths[s];tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(frame,separators=(',',':')));os.replace(tmp,path)
    return 1
def load_ecmwf_frame_archive(meta_path):
    """Reconstruct the internal archive solely from verified individual leads."""
    meta=json.loads(meta_path.read_text())
    if meta.get('frame_schema')!=1 or meta.get('grid')!=GRID:
        raise ValueError("Invalid ECMWF frame metadata")
    key=meta['run'].replace('-','').replace('T','').replace(':','')[:10]
    steps=meta['steps']
    if not steps or steps!=sorted(set(steps)):
        raise ValueError("Invalid forecast lead list")
    parts={k:[] for k in SCALES};header=None;size=NR*NC*2;verified=[]
    for lead in steps:
        path=ROOT/f"{PREFIX}-{key}-frame-{lead:03d}.json"
        try:
            f=json.loads(path.read_text())
            if f.get('run')!=meta['run'] or f.get('steps')!=[lead] or f.get('grid')!=GRID or f.get('model')!='ecmwf_ifs025' or f.get('encoding')!='gzip-int16-le':
                raise ValueError("Mismatched forecast frame")
            decoded={}
            for k,scale in SCALES.items():
                field=f['fields'][k]
                if field['scale']!=scale:raise ValueError("Mismatched field scale")
                raw=gzip.decompress(base64.b64decode(field['b64'],validate=True))
                if len(raw)!=size:raise ValueError("Invalid frame size")
                decoded[k]=raw
        except (OSError,ValueError,KeyError,TypeError,EOFError) as exc:
            # A corrupt or missing lead must not prevent all other valid leads from resuming.
            print("Repair invalid ECMWF frame",key,lead,type(exc).__name__,flush=True)
            path.unlink(missing_ok=True)
            continue
        for k in SCALES:parts[k].append(decoded[k])
        verified.append(lead);header=f
    if not verified:return None
    return {**header,'steps':verified,'at':meta['at'],'fields':{k:{'scale':scale,'b64':base64.b64encode(gzip.compress(b''.join(parts[k]),compresslevel=3)).decode('ascii')} for k,scale in SCALES.items()}}

def main(kind):
    steps=STEPS[:]
    run=choose(kind)
    if kind=="ecmwf" and run.hour in (6,18):steps=[s for s in steps if s<=90]
    key=run.strftime("%Y%m%d%H");latest=ROOT/(PREFIX+"-"+key+".json" if os.getenv("ATLAS_BACKFILL")=="1" else PREFIX+"-latest.json")
    # Resume the earliest missing leads directly instead of scanning the entire forecast backwards.
    prior=ROOT/(PREFIX+"-"+key+".json")
    frame_only=kind=="ecmwf" and os.getenv("ATLAS_ECMWF_FRAME_ONLY")=="1"
    archive_meta=ROOT/(PREFIX+'-'+key+'-meta.json')
    old_archive=None
    if frame_only and archive_meta.exists():
        try:
            old_archive=load_ecmwf_frame_archive(archive_meta)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            print("Cannot resume frame archive",type(exc).__name__,flush=True)
            if not prior.exists():raise
    if old_archive is None and prior.exists():old_archive=json.loads(prior.read_text())
    if old_archive is not None:
        old=old_archive
        if old.get('run')==run.strftime('%Y-%m-%dT%H:%M') and old.get('steps')==steps:
            meta={'run':old['run'],'steps':old['steps'],'at':old['at'],'grid':old['grid']}
            if kind=='ecmwf':meta['frame_schema']=ensure_ecmwf_frames(old)
            archive_meta=ROOT/(PREFIX+'-'+key+'-meta.json')
            if not archive_meta.exists() or json.loads(archive_meta.read_text())!=meta:archive_meta.write_text(json.dumps(meta))
            if os.getenv("ATLAS_BACKFILL")!="1":
                lm=ROOT/(PREFIX+'-meta.json')
                if not lm.exists() or json.loads(lm.read_text()).get('run','')<old['run']:
                    if not frame_only:latest.write_bytes(prior.read_bytes())
                    lm.write_text(json.dumps(meta))
                elif json.loads(lm.read_text()).get('run')==old['run'] and json.loads(lm.read_text())!=meta:lm.write_text(json.dumps(meta))
            return
    mapping=icoords(run) if kind=="icon" else None
    def read(s):
        a=eframe(run,s) if kind=="ecmwf" else iframe(run,s,mapping)
        for k in ("temperature_2m","pressure_msl","cloud_cover","total_water","snow_water"):
            if np.isfinite(a[k]).mean()<(0.99 if kind=="ecmwf" else .90):raise ValueError("Missing "+k)
        print(kind,key,s,"decoded",flush=True);return a
    old=None;oldsteps=[]
    if old_archive is not None:
        cand=old_archive
        if cand.get('grid')==GRID and cand.get('run')==run.strftime('%Y-%m-%dT%H:%M') and all(cand.get('fields',{}).get(k,{}).get('scale')==v for k,v in SCALES.items()):old=cand;oldsteps=cand['steps']
    wanted=steps[:]; batch_size=(3 if not oldsteps else 6) if kind=='ecmwf' else 3
    missing=[s for s in wanted if s not in oldsteps][:batch_size]
    decoded={}
    if kind=='ecmwf':
        def decode_lead(s):
            try:return s,read(s)
            except (ValueError,RuntimeError,FileNotFoundError,requests.RequestException) as exc:
                print('Lead unavailable',s,str(exc)[:160],flush=True);return s,None
        with ThreadPoolExecutor(max_workers=4) as pool:
            decoded={s:f for s,f in pool.map(decode_lead,missing) if f is not None}
    def safe(s):
        try:
            f=decoded.get(s) if kind=='ecmwf' else read(s)
            if f is None:return s,None
            f=f.copy();prevstep=max([x for x in wanted if x<s],default=0)
            if prevstep and kind=='ecmwf':
                if prevstep in decoded:prev=decoded[prevstep]
                else:
                    rows=eindex(run,prevstep);prev={'total_water':water(*efield(run,prevstep,rows,'tp')),'snow_water':water(*efield(run,prevstep,rows,'sf'))}
            else:prev=read(prevstep) if prevstep else {'total_water':0,'snow_water':0}
            tp=f.pop('total_water');sf=f.pop('snow_water');pt=prev['total_water'];ps=prev['snow_water'];delta=s-prevstep
            if np.nanmin(tp-pt)<-1 or np.nanmin(sf-ps)<-1:raise ValueError('Unexpected accumulation reset')
            p=np.maximum(tp-pt,0)/delta;ss=np.maximum(sf-ps,0)/delta;f.update(precipitation=p,snowfall=ss,rain=np.maximum(p-ss,0));return s,f
        except (ValueError,RuntimeError,FileNotFoundError,requests.RequestException) as exc:print('Lead unavailable',s,str(exc)[:160],flush=True);return s,None
    with ThreadPoolExecutor(max_workers=4 if kind=='ecmwf' else 3) as pool:new={s:f for s,f in pool.map(safe,missing) if f is not None}
    if EARLY and 3 not in oldsteps and 3 not in new:return
    if not new and old:
        if kind=='ecmwf':
            meta={'run':old['run'],'steps':old['steps'],'at':old['at'],'grid':old['grid'],'frame_schema':ensure_ecmwf_frames(old)}
            (ROOT/(PREFIX+'-'+key+'-meta.json')).write_text(json.dumps(meta))
            lm=ROOT/(PREFIX+'-meta.json')
            if lm.exists() and json.loads(lm.read_text()).get('run')==old['run']:lm.write_text(json.dumps(meta))
        return
    steps=sorted(set(oldsteps)|set(new))
    if not steps:raise ValueError('No valid forecast steps')
    vals={}
    for k,scale in SCALES.items():
        size=NR*NC*2;previous=gzip.decompress(base64.b64decode(old['fields'][k]['b64'])) if old else b''
        if len(previous)!=len(oldsteps)*size:raise ValueError('Invalid archive')
        chunks={s:previous[j*size:(j+1)*size] for j,s in enumerate(oldsteps)};chunks.update({s:encode(f[k],scale).tobytes() for s,f in new.items()});vals[k]={'scale':scale,'b64':base64.b64encode(gzip.compress(b''.join(chunks[s] for s in steps),compresslevel=3)).decode('ascii')}
    # Data is merged only within the same validated model run.
    doc={"schema":2,"encoding":"gzip-int16-le","source":('ECMWF IFS 0.25 Open Data (CC BY 4.0)' if EARLY else 'ECMWF IFS 0.1 Open Data (CC BY 4.0)') if kind=="ecmwf" else "DWD ICON-EU Open Data (native nearest sampling)","model":"ecmwf_ifs025" if kind=="ecmwf" else "icon_seamless","run":run.strftime("%Y-%m-%dT%H:%M"),"at":int(time.time()*1000),"grid":GRID,"steps":steps,"fields":vals,"snowfall_note":"3h mean estimated cm/h at 10:1 snow/water ratio"}
    latest_meta=ROOT/(PREFIX+'-meta.json')
    promote=os.getenv('ATLAS_BACKFILL')!='1' and (not latest_meta.exists() or json.loads(latest_meta.read_text()).get('run','')<=doc['run'])
    for path in ([] if frame_only else set([prior]+([ROOT/(PREFIX+'-latest.json')] if promote else []))):
        tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(doc,separators=(",",":")));os.replace(tmp,path)
    if not frame_only:
        for old in sorted((p for p in ROOT.glob(PREFIX+"-[0-9]*.json") if re.fullmatch(re.escape(PREFIX)+r"-\d{10}\.json",p.name)),reverse=True)[8:]:old.unlink()
    meta={"run":doc["run"],"steps":steps,"at":doc["at"],"grid":doc["grid"]}
    if kind=='ecmwf':
        meta['frame_schema']=ensure_ecmwf_frames(doc)
        for path in ROOT.glob(PREFIX+'-*-frame-*.json'):
            stamp=path.name[len(PREFIX)+1:len(PREFIX)+11]
            if not frame_only and stamp.isdigit() and not (ROOT/f'{PREFIX}-{stamp}.json').exists() and not (ROOT/f'{PREFIX}-{stamp}-meta.json').exists():path.unlink()
    (ROOT/(PREFIX+"-"+key+"-meta.json")).write_text(json.dumps(meta))
    if promote:latest_meta.write_text(json.dumps(meta))
    print("Published",kind,key,len(steps),flush=True)
if __name__=="__main__":main(sys.argv[1])
