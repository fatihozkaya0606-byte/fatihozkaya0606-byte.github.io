"""Independent NOAA AIGFS and ECMWF AIFS deterministic frames; 0.5 degree display grid."""
import sys, datetime as dt, json, gzip, base64, time, importlib.util, tempfile, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from eccodes import codes_grib_new_from_file,codes_get,codes_get_values,codes_release
from ecmwf.opendata import Client
KIND=sys.argv[1]
ROOT=Path("hava-atlas-pro/world");ROOT.mkdir(parents=True,exist_ok=True)
UTC=dt.timezone.utc;GRID=[-90,-180,.5,361,721];NR,NC=361,721
spec=importlib.util.spec_from_file_location("gfs",Path(__file__).with_name("build-long-gfs.py"));g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
g.LA,g.LO,g.STEP,g.NR,g.NC=GRID;g.LAT_IDX=np.rint((90-np.arange(-90,90.01,.5))*4).astype(int);g.LON_IDX=np.rint(np.arange(-180,180.01,.5)*4).astype(int)%1440
SCALES={'temperature_2m':10,'temperature_850hPa':10,'pressure_msl':10,'geopotential_500hPa':1,'wind_speed_10m':10,'cloud_cover':1,'snowfall':100,'rain':100,'precipitation':100,'snow_depth':1000}
SOURCE='NOAA AIGFS original 0.25 sampled 0.5' if KIND=='aigfs' else 'ECMWF AIFS Single CC BY 4.0 original 0.25 sampled 0.5'
def nurl(run,s,p):
    h=run.strftime('%H');return f'https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod/aigfs.{run:%Y%m%d}/{h}/model/atmos/grib2/aigfs.t{h}z.{p}.f{s:03}.grib2'
def noaa(run,s):
    u=nurl(run,s,'sfc');v=nurl(run,s,'pres');ri=g.inventory(u);pi=g.inventory(v)
    def sf(p,l):return g.record(u,ri,p,l)
    def pl(p,l):return g.record(v,pi,p,l)
    t=sf('TMP','2 m above ground');p=sf('PRMSL','mean sea level');t850=pl('TMP','850 mb');gh=pl('HGT','500 mb');u10=sf('UGRD','10 m above ground');v10=sf('VGRD','10 m above ground')
    return {'temperature_2m':t-273.15,'temperature_850hPa':t850-273.15,'pressure_msl':p/100,'geopotential_500hPa':gh,'wind_speed_10m':np.hypot(u10,v10)*3.6}
def sample(gid,run,s):
    if int(codes_get(gid,'dataDate'))!=int(run.strftime('%Y%m%d')) or int(codes_get(gid,'dataTime'))!=run.hour*100 or int(codes_get(gid,'endStep'))!=s:raise ValueError('Wrong cycle')
    ni,nj=int(codes_get(gid,'Ni')),int(codes_get(gid,'Nj'))
    dx=float(codes_get(gid,'iDirectionIncrementInDegrees'));dy=float(codes_get(gid,'jDirectionIncrementInDegrees'))
    if (ni,nj)!=(1440,721) or abs(dx-.25)>1e-6 or abs(dy-.25)>1e-6 or int(codes_get(gid,'jPointsAreConsecutive')):raise ValueError('Wrong grid')
    lat=float(codes_get(gid,'latitudeOfFirstGridPointInDegrees'));lon=float(codes_get(gid,'longitudeOfFirstGridPointInDegrees'))
    yi=np.rint((np.arange(-90,90.01,.5)-lat)/(dy if int(codes_get(gid,'jScansPositively')) else -dy)).astype(int)
    xi=np.rint((np.arange(-180,180.01,.5)-lon)/(-dx if int(codes_get(gid,'iScansNegatively')) else dx)).astype(int)%ni
    a=np.asarray(codes_get_values(gid),dtype=np.float32).reshape(nj,ni)[np.ix_(yi,xi)];a[~np.isfinite(a)|(np.abs(a)>1e9)]=np.nan;return a
def ecmwf(run,s):
    out={};c=Client(source='ecmwf',model='aifs-single',resol='0p25')
    with tempfile.TemporaryDirectory() as tmp:
        for k,params,lev in [('sfc',['2t','msl','10u','10v'],None),('pl',['t'],850),('pl500',['z'],500)]:
            p=Path(tmp)/(k+'.grib2');q=dict(date=int(run.strftime('%Y%m%d')),time=run.hour,stream='oper',type='fc',step=s,param=params,target=str(p))
            if lev:q['levtype']='pl';q['levelist']=lev
            c.retrieve(**q)
            with p.open('rb') as f:
                while (gid:=codes_grib_new_from_file(f)) is not None:
                    try:
                        name=str(codes_get(gid,'shortName'));out[name]=sample(gid,run,s)
                    finally:codes_release(gid)
    return {'temperature_2m':out['2t']-273.15,'temperature_850hPa':out['t']-273.15,'pressure_msl':out['msl']/100,'geopotential_500hPa':out['z']/9.80665,'wind_speed_10m':np.hypot(out['10u'],out['10v'])*3.6}
def encode(a,scale):
    b=np.full((NR,NC),-32768,dtype='<i2')
    if a is not None:
        ok=np.isfinite(a);b[ok]=np.clip(np.rint(a[ok]*scale),-32767,32767).astype('<i2')
    return {'scale':scale,'b64':base64.b64encode(gzip.compress(b.tobytes(),compresslevel=3)).decode()}
def write(p,j):
    t=p.with_suffix('.tmp');t.write_text(json.dumps(j,separators=(',',':')));os.replace(t,p)
def main():
    n=dt.datetime.now(UTC);n=n.replace(hour=n.hour//6*6,minute=0,second=0,microsecond=0);run=None;first=None
    reader=noaa if KIND=='aigfs' else ecmwf
    for i in range(5):
        candidate=n-dt.timedelta(hours=6*i)
        if os.getenv('ATLAS_AI_HOUR') and candidate.hour!=int(os.environ['ATLAS_AI_HOUR']):continue
        if os.getenv('ATLAS_AI_HOUR'):
            archive=ROOT/f'{KIND}-{candidate:%Y%m%d%H}-meta.json'
            expected=set(range(6,385 if KIND=='aigfs' else 361,6))
            if archive.exists() and expected.issubset(set(json.loads(archive.read_text()).get('steps',[]))):return
        try:
            existing=ROOT/f'{KIND}-{candidate:%Y%m%d%H}-006.json'
            if existing.exists():run=candidate;break
            first=reader(candidate,6);run=candidate;break
        except Exception as exc:print('Cycle unavailable',candidate,str(exc)[:180],flush=True)
    if run is None:raise RuntimeError('No validated AI cycle')
    key=run.strftime('%Y%m%d%H');runstr=run.strftime('%Y-%m-%dT%H:%M');prefix=KIND+'-'+key
    steps=list(range(6,385 if KIND=='aigfs' else 361,6))
    def build(s):
        p=ROOT/f'{prefix}-{s:03}.json'
        if p.exists():return
        try:
            f=first if s==6 and first is not None else reader(run,s)
            for k in ('temperature_2m','temperature_850hPa','pressure_msl'):
                if np.isfinite(f[k]).mean()<.98:raise ValueError('Incomplete '+k)
            write(p,{'schema':2,'encoding':'gzip-int16-le','model':KIND,'source':SOURCE,'run':runstr,'at':int(time.time()*1000),'grid':GRID,'steps':[s],'fields':{k:encode(f.get(k),v) for k,v in SCALES.items()}})
        except Exception as exc:print('Lead unavailable',s,str(exc)[:180],flush=True)
    missing=[s for s in steps if not (ROOT/f'{prefix}-{s:03}.json').exists()][:16]
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(build,missing))
    done=[s for s in steps if (ROOT/f'{prefix}-{s:03}.json').exists()]
    if not done:raise RuntimeError('No verified AI frames')
    archive=ROOT/f'{prefix}-meta.json';latest=ROOT/f'{KIND}-meta.json'
    prev=json.loads(archive.read_text()) if archive.exists() else None
    if prev and prev.get('steps')==done:
        if not os.getenv('ATLAS_AI_HOUR') and (not latest.exists() or json.loads(latest.read_text()).get('run','')<=runstr) and (not latest.exists() or json.loads(latest.read_text()).get('steps')!=done or json.loads(latest.read_text()).get('run')!=runstr):write(latest,prev)
        return
    meta={'model':KIND,'source':SOURCE,'run':runstr,'at':int(time.time()*1000),'grid':GRID,'steps':done};write(archive,meta)
    if not os.getenv('ATLAS_AI_HOUR') and (not latest.exists() or json.loads(latest.read_text()).get('run','')<=runstr):write(latest,meta)
if __name__=='__main__':main()
