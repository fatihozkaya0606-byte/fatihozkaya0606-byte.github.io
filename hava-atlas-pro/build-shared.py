"""Publish shared non-commercial forecasts. Never retry a rate-limited API."""
import json,time,urllib.request,urllib.parse,urllib.error,os,datetime,subprocess
from pathlib import Path
ROOT=Path('hava-atlas-pro/shared')
ROOT.mkdir(parents=True,exist_ok=True)
MODELS={'ecmwf_ifs025':['ecmwf_ifs025'],'gfs_seamless':['ncep_gfs013','ncep_gfs025'],'icon_seamless':['dwd_icon_global_native','dwd_icon_eu_native']}
REGIONS={'wide':(25,10,2.5,17,23),'tr':(35.5,25.5,.75,10,28)}
FIELDS='temperature_850hPa,temperature_2m,relative_humidity_2m,precipitation,rain,showers,snowfall,weather_code,wind_speed_10m,snow_depth'
def request(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'HavaAtlasPro forecast cache/1.0'}),timeout=60) as r:
        return json.load(r)
def metadata(model):
    a=[]
    for k in MODELS[model]:
        try:
            j=request('https://api.open-meteo.com/data/'+k+'/static/meta.json')
            a.append(':'.join(str(int(j.get(f,0) or 0)) for f in ['last_run_initialisation_time','last_run_availability_time','last_run_modification_time']))
        except Exception:
            return None
    return '|'.join(a)
def atomic(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,separators=(',',':'),allow_nan=False),encoding='utf8')
    tmp.replace(path)
def fetch(points,model,fields=FIELDS):
    q={'latitude':','.join(str(p[0]) for p in points),'longitude':','.join(str(p[1]) for p in points),'models':model,'hourly':fields,'forecast_days':7 if model=='icon_seamless' else 10,'timezone':'Europe/Istanbul','cell_selection':'nearest'}
    url='https://api.open-meteo.com/v1/forecast?'+urllib.parse.urlencode(q)
    try:
        result=request(url)
    except urllib.error.HTTPError as e:
        if e.code==400 and fields==FIELDS:
            return fetch(points,model,'temperature_850hPa,temperature_2m,precipitation,snowfall,wind_speed_10m,snow_depth')
        raise
    result=result if isinstance(result,list) else [result]
    if len(result)!=len(points) or not all(x.get('hourly',{}).get('time') for x in result):
        raise ValueError('Incomplete forecast')
    for p,x in zip(points,result):
        x.update(lat=p[0],lon=p[1])
    return result
def stamp():return int(time.time()*1000)
def publish(path):
    subprocess.run(['git','add',str(path)],check=True)
    if subprocess.run(['git','diff','--cached','--quiet']).returncode:
        subprocess.run(['git','commit','-m','Publish '+path.name],check=True)
        subprocess.run(['git','pull','--rebase','origin','main'],check=True)
        subprocess.run(['git','push','origin','HEAD:main'],check=True)
for m in MODELS:
    try:
        point=fetch([(40.48,33.28)],m)[0]
        atomic(ROOT/(m+'-saban.json'),dict(model=m,at=stamp(),data=point))
    except Exception as e:
        print(m,'point',str(e),flush=True)
        if isinstance(e,urllib.error.HTTPError) and e.code==429:raise
# Commit small exact-location data before the larger regional fetch.
os.system("git add hava-atlas-pro/shared/*-saban.json && (git diff --cached --quiet || (git commit -m 'Refresh shared Sabanözü model forecasts' && git pull --rebase origin main && git push origin HEAD:main))")
for region,(la,lo,step,rows,cols) in REGIONS.items():
    for m in MODELS:
        path=ROOT/(m+'-'+region+'.json')
        sig=metadata(m)
        if path.exists() and sig:
            try:
                old=json.loads(path.read_text())
                if old.get('signature')==sig and stamp()-old['at']<8*3600000:continue
            except Exception:pass
        # A complete low-resolution preview, published before expensive fine grids.
        if not path.exists():
            preview=ROOT/(m+'-'+region+'-preview.json')
            if not preview.exists():
                pla,plo,ps,pr,pc=(25,10,5,9,12) if region=='wide' else (35.5,25.5,1.5,5,14)
                pp=[(pla+y*ps,plo+x*ps) for y in range(pr) for x in range(pc)]
                pd=[]
                try:
                    for i in range(0,len(pp),25):
                        pd.extend(fetch(pp[i:i+25],m));time.sleep(3)
                    atomic(preview,dict(model=m,region=region,at=stamp(),signature=None,grid=[pla,plo,ps,pr,pc],data=pd))
                    publish(preview)
                except Exception as e:
                    print('Preview:',m,region,str(e),flush=True)
                    if isinstance(e,urllib.error.HTTPError) and e.code==429:raise
                # Defer detailed grid to the next scheduled cycle to respect the quota.
                continue
        points=[(la+y*step,lo+x*step) for y in range(rows) for x in range(cols)]
        data=[]
        try:
            for i in range(0,len(points),25):
                data.extend(fetch(points[i:i+25],m))
                time.sleep(5)
            if len(data)!=len(points):raise ValueError('Partial grid')
            end_sig=metadata(m)
            atomic(path,dict(model=m,region=region,at=stamp(),signature=sig if sig==end_sig else None,grid=[la,lo,step,rows,cols],data=data))
            publish(path)
            print(m,region,len(data),flush=True)
        except Exception as e:
            print(m,region,str(e),flush=True)
            if isinstance(e,urllib.error.HTTPError) and e.code==429:raise
