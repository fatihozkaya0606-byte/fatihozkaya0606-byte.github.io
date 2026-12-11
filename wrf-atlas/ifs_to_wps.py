#!/usr/bin/env python3
"""Convert actual ECMWF IFS open GRIB2 fields to documented WPS v5 intermediate records.
This bypasses WPS's legacy GRIB2 soil decoder, NOT the WRF numerical model.
References:
https://www.ecmwf.int/en/forecasts/datasets/open-data
https://www2.mmm.ucar.edu/wrf/users/wrf_users_guide/build/html/wps.html
Data: ECMWF IFS Open Data, CC BY 4.0. No GFS substitution.
"""
import argparse, datetime as dt, pathlib as P, struct
import numpy as np
from eccodes import codes_grib_new_from_file, codes_get, codes_get_array, codes_get_values, codes_release
LEVELS=(1000,925,850,700,600,500,400,300,250,200,150,100,50,10)
PL={'t':('TT','K'),'u':('UU','m s-1'),'v':('VV','m s-1'),'r':('RH','%'),'gh':('GHT','m')}
SFC={'sp':('PSFC','Pa'),'msl':('PMSL','Pa'),'skt':('SKINTEMP','K'),'2t':('TT','K'),'10u':('UU','m s-1'),'10v':('VV','m s-1')}
OTHER={'2d','sd','rsn','lsm','z','sot','vsw'}
LAYERS=('000007','007028','028100','100289')
def record(f,data):
    n=struct.pack('>i',len(data));f.write(n);f.write(data);f.write(n)
def padded(s,n):
    b=s.encode('ascii');assert len(b)<=n;return b.ljust(n,b' ')
def write_field(f,when,h,field,units,level,arr,lat,lon):
    ny,nx=arr.shape
    if not np.isfinite(arr).all():raise ValueError('Non-finite '+field)
    record(f,struct.pack('>i',5))
    record(f,struct.pack('>24sf32s9s25s46sfiii',padded(when.strftime('%Y-%m-%d_%H:%M:%S'),24),float(h),padded('ECMWF IFS Open Data',32),padded(field,9),padded(units,25),padded(field,46),float(level),nx,ny,0))
    record(f,struct.pack('>8sfffff',b'SWCORNER',float(lat[0]),float(lon[0]),float(lat[1]-lat[0]),float(lon[1]-lon[0]),6371.229))
    record(f,struct.pack('>i',0))  # Earth-relative wind, not rotated grid wind
    record(f,np.asarray(arr,dtype='>f4',order='C').tobytes(order='C'))
def read_fields(path,init,h):
    data={};units={};signature=None
    with path.open('rb') as f:
        while (gid:=codes_grib_new_from_file(f)) is not None:
            try:
                name=codes_get(gid,'shortName');typ=codes_get(gid,'typeOfLevel');level=int(codes_get(gid,'level'))
                if typ=='isobaricInhPa':
                    if name not in PL or level not in LEVELS:continue
                    key=(name,level)
                elif name in ('sot','vsw'):
                    # IFS local GRIB2 type 151 encodes layer bounds 0–1 through 3–4.
                    if codes_get(gid,'typeOfFirstFixedSurface',int)==151:
                        level=int(codes_get(gid,'scaledValueOfSecondFixedSurface'))
                    if level not in (1,2,3,4):raise ValueError('Unexpected soil layer: '+str(level))
                    key=(name,level)
                elif name in SFC or name in OTHER:key=(name,0)
                else:continue
                if key in data:raise ValueError('Duplicate IFS field: '+str(key))
                if int(codes_get(gid,'dataDate'))!=int(init.strftime('%Y%m%d')) or int(codes_get(gid,'dataTime'))!=init.hour*100:raise ValueError('Mixed source initialization')
                valid=init+dt.timedelta(hours=h)
                if int(codes_get(gid,'validityDate'))!=int(valid.strftime('%Y%m%d')) or int(codes_get(gid,'validityTime'))!=valid.hour*100:raise ValueError('Unexpected IFS validity')
                if codes_get(gid,'gridType')!='regular_ll' or int(codes_get(gid,'jPointsAreConsecutive')) or int(codes_get(gid,'alternativeRowScanning')):raise ValueError('Unsupported IFS grid layout')
                ni,nj=int(codes_get(gid,'Ni')),int(codes_get(gid,'Nj'))
                sig=tuple(codes_get(gid,k) for k in ('Ni','Nj','latitudeOfFirstGridPointInDegrees','longitudeOfFirstGridPointInDegrees','iDirectionIncrementInDegrees','jDirectionIncrementInDegrees','iScansNegatively','jScansPositively'))
                if signature is None:
                    signature=sig
                    lat0,lon0=sig[2],sig[3]
                    la=lat0+np.arange(nj)*sig[5]*(1 if sig[7] else -1)
                    lo=(lon0+np.arange(ni)*sig[4]*(-1 if sig[6] else 1)+180)%360-180
                    ii=np.where((lo>=5)&(lo<=65))[0];jj=np.where((la>=15)&(la<=65))[0]
                    ii=ii[np.argsort(lo[ii])];jj=jj[np.argsort(la[jj])]
                    lat,lon=la[jj],lo[ii]
                    if len(lat)<100 or len(lon)<100 or not np.allclose(np.diff(lat),sig[5]) or not np.allclose(np.diff(lon),sig[4]):raise ValueError('Missing regional input coverage')
                elif sig!=signature:raise ValueError('Mixed IFS grids')
                vals=codes_get_values(gid).reshape(nj,ni)[np.ix_(jj,ii)]
                if int(codes_get(gid,'bitmapPresent')):
                    missing=float(codes_get(gid,'missingValue'));vals=np.where(vals==missing,np.nan,vals)
                data[key]=vals
                units[key]=codes_get(gid,'units')
            finally:codes_release(gid)
    if signature is None:raise ValueError('No IFS data')
    return data,units,lat,lon
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--grib',type=P.Path,required=True);p.add_argument('--output',type=P.Path,required=True);p.add_argument('--hours',type=int,choices=[3,6,12,24],default=24);a=p.parse_args()
    init=dt.datetime.strptime(a.run,'%Y%m%d%H');a.output.mkdir(parents=True,exist_ok=False);static=None;reference=None
    for h in range(0,a.hours+1,3):
        d,u,lat,lon=read_fields(a.grib/f'ifs-{h:03d}.grib2',init,h)
        if reference is None:reference=(lat.copy(),lon.copy())
        elif not np.array_equal(reference[0],lat) or not np.array_equal(reference[1],lon):raise ValueError('Grid changed between hours')
        def get(name,level=0):
            k=(name,level)
            if k not in d:raise ValueError(f'IFS +{h}: missing {name} level {level}')
            v=d[k]
            if not np.isfinite(v).all():raise ValueError(f'IFS +{h}: missing values in {k}')
            return v
        if h==0:
            static=(get('z')/9.80665,(get('lsm')>=.5).astype(float))
        height,mask=static
        when=init+dt.timedelta(hours=h)
        with (a.output/('FILE:'+when.strftime('%Y-%m-%d_%H'))).open('wb') as f:
            def emit(field,unit,lev,val):write_field(f,when,h,field,unit,lev,val,lat,lon)
            for lev in LEVELS:
                for name,(field,unit) in PL.items():emit(field,unit,lev*100,get(name,lev))
            for name,(field,unit) in SFC.items():emit(field,unit,200100,get(name))
            # Derive surface RH from actual 2 m temperature/dewpoint (Magnus formula).
            t=get('2t')-273.15;td=get('2d')-273.15
            rh=np.clip(100*np.exp(17.625*td/(243.04+td)-17.625*t/(243.04+t)),0,100)
            emit('RH','%',200100,rh)
            emit('SOILHGT','m',200100,height);emit('LANDSEA','fraction',200100,mask)
            for lev,suffix in enumerate(LAYERS,1):
                emit('ST'+suffix,'K',200100,get('sot',lev))
                emit('SM'+suffix,'m3 m-3',200100,get('vsw',lev))
            # Water-equivalent snow depth, not geometric depth. Derive physical depth from observed model density.
            swe=get('sd')
            unit=str(u[('sd',0)]).lower()
            if unit in ('m','m of water equivalent'):swe=swe*1000.
            elif unit not in ('kg m**-2','kg m-2','kg m^-2'):raise ValueError('Unknown IFS snow water equivalent unit: '+unit)
            if np.any(swe<0):raise ValueError('Negative snow water equivalent')
            rho=d.get(('rsn',0))
            if rho is None or np.any((swe>0)&(~np.isfinite(rho)|(rho<=0))):raise ValueError('Missing snow density where snow exists')
            snowh=np.divide(swe,rho,out=np.zeros_like(swe),where=swe>0)
            emit('SNOW','kg m-2',200100,swe);emit('SNOWH','m',200100,snowh)
        print('Validated ECMWF IFS intermediate',when,flush=True)
if __name__=='__main__':main()
