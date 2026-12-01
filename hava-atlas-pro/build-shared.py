"""Refresh model-specific forecasts after the provider publishes a new run."""
import json,time,urllib.request,urllib.parse,urllib.error,datetime,subprocess
from pathlib import Path
ROOT=Path('hava-atlas-pro/shared');ROOT.mkdir(parents=True,exist_ok=True)
MODELS={'ecmwf_ifs025':['ecmwf_ifs025'],'gfs_seamless':['ncep_gfs013','ncep_gfs025'],'icon_seamless':['dwd_icon_global_native','dwd_icon_eu_native']}
REGIONS={'local':(39.73,32.28,.25,7,9),'tr':(35.5,25.5,.75,10,28),'wide':(25,10,2.5,17,23)}
FIELDS='temperature_850hPa,temperature_2m,precipitation,rain,showers,snowfall,wind_speed_10m,snow_depth'
DETAIL=FIELDS+',weather_code,relative_humidity_2m'
def request(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'HavaAtlasPro model forecast cache/2.0'}),timeout=45) as r:
        return json.load(r)
def metadata(model):
    a=[]
    for k in MODELS[model]:
        try:
            j=request('https://api.open-meteo.com/data/'+k+'/static/meta.json')
            run=int(j['last_run_initialisation_time']);avail=int(j['last_run_availability_time'])
            mod=int(j.get('last_run_modification_time',0) or 0)
            if run<=0 or avail<run:return None
            if time.time()<avail+600:return None
            a.append(f'{run}:{avail}:{mod}')
        except Exception as e:
            print('Metadata',k,str(e),flush=True);return None
    return '|'.join(a)
def stamp():return int(time.time()*1000)
def read(path):
    try:return json.loads(path.read_text())
    except Exception:return {}
def atomic(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,separators=(',',':'),allow_nan=False),encoding='utf8');tmp.replace(path)
def publish(path):
    subprocess.run(['git','add',str(path)],check=True)
    if subprocess.run(['git','diff','--cached','--quiet']).returncode:
        subprocess.run(['git','commit','-m','Refresh selected model '+path.name],check=True)
        subprocess.run(['git','pull','--rebase','origin','main'],check=True)
        subprocess.run(['git','push','origin','HEAD:main'],check=True)
def fetch(points,model,fields=FIELDS,detail=False):
    q={'latitude':','.join(str(p[0]) for p in points),'longitude':','.join(str(p[1]) for p in points),'models':model,'hourly':fields,'forecast_days':7 if model=='icon_seamless' else 10,'timezone':'Europe/Istanbul'}
    if not detail:q['cell_selection']='nearest'
    url='https://api.open-meteo.com/v1/forecast?'+urllib.parse.urlencode(q)
    try:result=request(url)
    except urllib.error.HTTPError as e:
        if e.code==400 and ('rain' in fields or 'showers' in fields):
            return fetch(points,model,','.join(x for x in fields.split(',') if x not in ['rain','showers']),detail)
        raise
    result=result if isinstance(result,list) else [result]
    if len(result)!=len(points) or not all(x.get('hourly',{}).get('time') and x['hourly'].get('snowfall') is not None for x in result):raise ValueError('Incomplete model response')
    for p,x in zip(points,result):x.update(lat=p[0],lon=p[1])
    return result
# Persist a conservative daily location request budget to avoid repeated bulk requests.
budgetpath=ROOT/'request-budget.json'
budget=read(budgetpath)
today=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
if budget.get('date')!=today:budget={'date':today,'used':0}
def reserve(n):
    if budget['used']+n>8500:raise RuntimeError('Daily bulk budget reached')
    budget['used']+=n
def savebudget():
    atomic(budgetpath,budget);publish(budgetpath)
def fresh(old,sig):
    return bool(sig and old.get('signature')==sig)
def run():
    signatures={m:metadata(m) for m in MODELS}
    # The exact point is always prioritized, never blended with another model.
    for m,sig in signatures.items():
        path=ROOT/(m+'-saban.json');old=read(path)
        if fresh(old,sig) or (not sig and stamp()-old.get('at',0)<3*3600000):continue
        try:
            reserve(2);p=fetch([(40.48,33.28)],m,DETAIL,True)[0]
            end=metadata(m);atomic(path,dict(model=m,at=stamp(),signature=sig if end==sig else None,data=p));publish(path)
        except urllib.error.HTTPError as e:
            if e.code==429:raise
            print('Point',m,str(e),flush=True)
        except Exception as e:print('Point',m,str(e),flush=True)
    # Local detail is prioritized over country and wide-area grids.
    for region,(la,lo,step,rows,cols) in REGIONS.items():
        for m,sig in signatures.items():
            path=ROOT/(m+'-'+region+'.json');old=read(path)
            if fresh(old,sig) or (not sig and stamp()-old.get('at',0)<6*3600000):continue
            points=[(round(la+y*step,4),round(lo+x*step,4)) for y in range(rows) for x in range(cols)]
            # Hold an existing map when the current run cannot be identified.
            if not sig and old:continue
            try:
                reserve(len(points));data=[]
                for i in range(0,len(points),25):
                    data.extend(fetch(points[i:i+25],m));time.sleep(2)
                if len(data)!=len(points):raise ValueError('Partial grid')
                end=metadata(m)
                atomic(path,dict(model=m,region=region,at=stamp(),signature=sig if sig==end else None,grid=[la,lo,step,rows,cols],data=data));publish(path)
            except urllib.error.HTTPError as e:
                print(m,region,str(e),flush=True)
                if e.code==429:raise
            except Exception as e:print(m,region,str(e),flush=True)
try:run()
finally:savebudget()
