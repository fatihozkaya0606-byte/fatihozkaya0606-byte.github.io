"""Independent, optional instantaneous IFS rain/snow overlay.
Uses official tprate (liquid equivalent) and ptype; does not alter accumulated fields.
"""
import sys, os, json, datetime as dt, importlib.util, base64, gzip, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

ROOT=Path(__file__).resolve().parent/'raw'
OUT=ROOT/'instant'; OUT.mkdir(parents=True,exist_ok=True)
UTC=dt.timezone.utc
SPECS={'tr':('ecmwf-hd-long',False,False),'eu':('ecmwf-europe-long',False,True),'early':('ecmwf-early-long',True,True)}
SOURCE='ECMWF IFS Open Data instantaneous tprate/ptype'

def builder(region):
    _,early,eu=SPECS[region]
    os.environ['ATLAS_ECMWF_EARLY']='1' if early else '0'
    previous=sys.argv
    try:
        sys.argv=['builder','ecmwf']+(['europe'] if eu else [])
        spec=importlib.util.spec_from_file_location('atlas_'+region,Path(__file__).with_name('build-long-hd.py'))
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
    finally:sys.argv=previous

def rate_mm_hour(a,keys):
    # ecCodes reports kg m**-2 s**-1 for tprate (1 kg/m² = 1 mm water).
    unit=str(keys.get('units','')).lower().replace(' ','').replace('**','^')
    if 'kg' in unit and ('s^-1' in unit or 's-1' in unit or '/s' in unit): factor=3600
    elif unit in ('m/s','ms^-1','ms-1'):factor=3600000
    elif unit in ('mm/h','mm/hr','mmh^-1','mmh-1'):factor=1
    else:raise ValueError('Unrecognized tprate units: '+unit)
    # Never interpret accumulated or averaged values as instantaneous.
    if keys.get('stepType')!='instant' and (keys.get('startStep') is None or keys.get('startStep')!=keys.get('endStep')):raise ValueError('Not an instantaneous rate')
    out=np.asarray(a,dtype=np.float32)*factor
    out[(out<0)|(~np.isfinite(out))]=np.nan
    return out

def packed(a,scale):
    out=np.full(a.shape,-32768,dtype='<i2');mask=np.isfinite(a)
    out[mask]=np.rint(np.clip(a[mask]*scale,0,32767)).astype('<i2')
    return {'scale':scale,'b64':base64.b64encode(gzip.compress(out.tobytes(),compresslevel=4)).decode('ascii')}

def fetch(mod,region,run,lead,path):
    try:
        ix=mod.eindex(run,lead)
        if not all(any(r.get('param')==p and r.get('levtype')=='sfc' for r in ix) for p in ('tprate','ptype')):
            raise ValueError('Open data index does not contain tprate and ptype')
        with ThreadPoolExecutor(max_workers=2) as pool:
            rf=pool.submit(mod.efield,run,lead,ix,'tprate'); pf=pool.submit(mod.efield,run,lead,ix,'ptype')
            rate=rate_mm_hour(*rf.result()); phase,keys=pf.result()
        if keys.get('stepType')!='instant' and (keys.get('startStep') is None or keys.get('startStep')!=keys.get('endStep')):raise ValueError('Not instantaneous phase')
        phase=np.asarray(phase,dtype=np.float32)
        valid=(np.isfinite(phase)&(phase>=0)&(phase<=255)&(phase==np.rint(phase)))
        phase=np.where(valid,phase,np.where(np.isfinite(rate)&(rate<.05),0,np.nan))
        if rate.shape!=tuple(mod.GRID[3:]) or phase.shape!=rate.shape or np.isfinite(rate).mean()<.98 or np.isfinite(phase).mean()<.98:raise ValueError('Incomplete instant field')
        doc={'schema':1,'source':SOURCE,'run':run.strftime('%Y-%m-%dT%H:%M'),'lead':lead,'grid':mod.GRID,'units':'mm/h','fields':{'rate':packed(rate,100),'ptype':packed(phase,1)}}
        tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(doc,separators=(',',':')));os.replace(tmp,path)
        print('Verified instantaneous',region,run.isoformat(),lead,'max mm/h',float(np.nanmax(rate)),flush=True)
        return True
    except Exception as e:
        print('Instant field unavailable; mean fallback preserved',region,run.isoformat(),lead,type(e).__name__,str(e)[:180],flush=True)
        return False

def candidates(region):
    prefix=SPECS[region][0];now=dt.datetime.now(UTC)
    items=[]
    for p in ROOT.glob(prefix+'-*-meta.json'):
        if not re.fullmatch(re.escape(prefix)+r'-\d{10}-meta\.json',p.name):continue
        try:
            m=json.loads(p.read_text());run=dt.datetime.fromisoformat(m['run']).replace(tzinfo=UTC)
            if not dt.timedelta(0)<=now-run<=dt.timedelta(hours=36):continue
            if m['grid']!=list(builder_grids[region]):continue
            for lead in m['steps']:
                if not isinstance(lead,int) or not 0<=lead<=360:continue
                path=OUT/f'ecmwf-instant-{region}-{run:%Y%m%d%H}-{lead:03}.json'
                if path.exists():continue
                # Prioritize nearest valid forecasts, but also keep the exact user comparison
                # for this deployment (18 Dec 00Z +105).
                valid=run+dt.timedelta(hours=lead)
                priority=(-1 if run.strftime('%Y%m%d%H')=='2026121800' and lead==105 else 0, 0 if valid>=now else 1, abs((valid-now).total_seconds()),-run.timestamp())
                items.append((priority,run,lead,path))
        except (OSError,KeyError,TypeError,ValueError):continue
    return sorted(items,key=lambda x:x[0])

builder_grids={'tr':[31,22,.1,151,261],'eu':[29,-20,.2,216,341],'early':[29,-20,.25,173,273]}
def main():
    # Independent bounded jobs do not block the regular model publisher.
    total=0
    for region,limit in [('tr',12),('eu',8),('early',6)]:
        todo=candidates(region)[:min(limit,int(os.getenv('ATLAS_INSTANT_LIMIT',str(limit))))]
        if not todo:continue
        mod=builder(region)
        with ThreadPoolExecutor(max_workers=2) as pool:
            total+=sum(pool.map(lambda q:fetch(mod,region,q[1],q[2],q[3]),todo))
    print('Published verified instant frames:',total,flush=True)
    # Existing overlays are immutable; older cycles are retained for 72 hours.
    cutoff=(dt.datetime.now(UTC)-dt.timedelta(hours=72)).strftime('%Y%m%d%H')
    for p in OUT.glob('ecmwf-instant-*-*.json'):
        m=re.search(r'-(\d{10})-\d{3}\.json$',p.name)
        if m and m.group(1)<cutoff:p.unlink()
if __name__=='__main__':main()
