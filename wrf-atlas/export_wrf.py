#!/usr/bin/env python3
"""Publish an actual completed WRF run as a static JSON feed for Atlas.
No forecast is generated here; all values originate in wrfout NetCDF.
Requires netCDF4, numpy. Output directory must not exist.
"""
import argparse, pathlib as P, json, datetime as dt
import numpy as np
from netCDF4 import Dataset, chartostring

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run_dir',type=P.Path);p.add_argument('output',type=P.Path)
    p.add_argument('--run',required=True,help='UTC YYYYMMDDHH')
    p.add_argument('--source',choices=['GFS','ECMWF'],default='GFS')
    p.add_argument('--first',type=int,default=0)
    p.add_argument('--last',type=int,default=24)
    a=p.parse_args()
    if not 0<=a.first<=a.last<=48: raise ValueError('Invalid lead range')
    init=dt.datetime.strptime(a.run,'%Y%m%d%H')
    if not any('SUCCESS COMPLETE WRF' in f.read_text(errors='replace') for f in a.run_dir.glob('rsl.out.0000')):raise SystemExit('Completed WRF run required')
    a.output.mkdir(parents=True,exist_ok=False)
    manifest={'schema':'atlas-wrf-arw-v1','source':'WRF-ARW / '+a.source,'run':init.strftime('%Y-%m-%dT%H:%M:%SZ'),'domains':[]}
    for dom,dx in [('d01',9),('d02',3)]:
        files=sorted(a.run_dir.glob('wrfout_'+dom+'_*'))
        if not files:raise RuntimeError('Missing '+dom)
        folder=a.output/dom;folder.mkdir()
        frames=[];grid=None
        for f in files:
            with Dataset(str(f)) as nc:
                if not np.isclose(float(nc.getncattr('DX')),dx*1000):raise ValueError('Resolution mismatch')
                for k in range(len(nc.dimensions['Time'])):
                    s=str(chartostring(nc['Times'][k,:]));valid=dt.datetime.strptime(s,'%Y-%m-%d_%H:%M:%S')
                    h=int((valid-init).total_seconds()/3600)
                    if valid!=init+dt.timedelta(hours=h) or h<0 or h>48:raise ValueError('Invalid time')
                    def get(key):
                        arr=np.asarray(np.ma.filled(nc[key][k],np.nan),dtype=float)
                        return arr
                    lat,lon=get('XLAT'),get('XLONG')
                    if grid is None:
                        grid={'rows':lat.shape[0],'cols':lat.shape[1],'lat':np.round(lat,5).ravel().tolist(),'lon':np.round(lon,5).ravel().tolist()}
                        (folder/'grid.json').write_text(json.dumps(grid,allow_nan=False,separators=(',',':')))
                    def pack(x):
                        return [round(float(v),2) if np.isfinite(v) else None for v in x.ravel()]
                    # WRF SNOWNC is cumulative nonconvective frozen precipitation water equivalent, NOT snow depth.
                    fields={'temperature_2m':pack(get('T2')-273.15),'snow_depth':pack(get('SNOWH')*100),'snow_water_equivalent':pack(get('SNOWNC')),'precipitation_total':pack(get('RAINC')+get('RAINNC')),'wind_speed_10m':pack(np.hypot(get('U10'),get('V10'))*3.6)}
                    if 'CLDFRA' in nc.variables:fields['cloud_max']=pack(np.nanmax(get('CLDFRA'),axis=0)*100)
                    name=f'{h:03d}.json';(folder/name).write_text(json.dumps({'lead':h,'valid':valid.strftime('%Y-%m-%dT%H:%M:%SZ'),'fields':fields},allow_nan=False,separators=(',',':')))
                    frames.append({'lead':h,'file':dom+'/'+name})
        leads=[x['lead'] for x in frames]
        if leads!=list(range(a.first,a.last+1)):raise RuntimeError('Incomplete hourly outputs')
        manifest['domains'].append({'id':dom,'km':dx,'grid':dom+'/grid.json','frames':frames})
    (a.output/'manifest.json').write_text(json.dumps(manifest,allow_nan=False,separators=(',',':')))
if __name__=='__main__':main()
