import json
import numpy as np
from netCDF4 import Dataset
url='https://psl.noaa.gov/thredds/dodsC/Datasets/ncep.reanalysis.derived/pressure/air.day.ltm.1991-2020.nc'
with Dataset(url) as ds:
    lat=np.asarray(ds['lat'][:]); lon=np.asarray(ds['lon'][:]); lev=np.asarray(ds['level'][:])
    yi=np.where((lat>=20)&(lat<=70))[0]; xi=np.where((lon>=0)&(lon<=70))[0]
    li=int(np.argmin(abs(lev-850)))
    assert lev[li]==850
    a=np.ma.asarray(ds['air'][:,li,int(yi.min()):int(yi.max())+1,int(xi.min()):int(xi.max())+1])
    order=np.argsort(lat[yi]); a=a[:,order,:]
    assert a.shape[0] in (365,366)
    assert len(yi)>=21 and len(xi)>=29
    assert ds['air'].units in ('degK','K','kelvin')
    a=np.ma.filled(a,np.nan)-273.15
    days=[[round(float(v),2) if np.isfinite(v) and -100<float(v)<70 else None for v in row.flatten()] for row in a]
    assert sum(v is not None for row in days for v in row)>10000
    with open('hava-atlas-pro/climate850-regional.json','w') as f:
        json.dump(dict(period='1991-2020',source='NOAA PSL NCEP/NCAR Reanalysis daily long-term mean',lat=lat[yi][order].tolist(),lon=lon[xi].tolist(),days=days),f,separators=(',',':'),allow_nan=False)
