"""Refresh model-specific forecasts after the provider publishes a new run."""
import json,time,urllib.request,urllib.parse,urllib.error,datetime,subprocess
from pathlib import Path
ROOT=Path('hava-atlas-pro/shared');ROOT.mkdir(parents=True,exist_ok=True)
MODELS={'ecmwf_ifs025':['ecmwf_ifs025'],'gfs_seamless':['ncep_gfs013','ncep_gfs025'],'icon_seamless':['dwd_icon_global_native','dwd_icon_eu_native']}
REGIONS={'tr':(32.5,23,.5,28,50),'wide':(25,10,2.5,17,23)}
CITIES=json.loads("[{\"name\":\"Adana\",\"lat\":37,\"lon\":35.32},{\"name\":\"Adıyaman\",\"lat\":37.76,\"lon\":38.28},{\"name\":\"Afyonkarahisar\",\"lat\":38.76,\"lon\":30.54},{\"name\":\"Ağrı\",\"lat\":39.72,\"lon\":43.05},{\"name\":\"Amasya\",\"lat\":40.65,\"lon\":35.83},{\"name\":\"Ankara\",\"lat\":39.93,\"lon\":32.85},{\"name\":\"Antalya\",\"lat\":36.9,\"lon\":30.7},{\"name\":\"Artvin\",\"lat\":41.18,\"lon\":41.82},{\"name\":\"Aydın\",\"lat\":37.85,\"lon\":27.84},{\"name\":\"Balıkesir\",\"lat\":39.65,\"lon\":27.88},{\"name\":\"Bilecik\",\"lat\":40.14,\"lon\":29.98},{\"name\":\"Bingöl\",\"lat\":38.89,\"lon\":40.5},{\"name\":\"Bitlis\",\"lat\":38.4,\"lon\":42.11},{\"name\":\"Bolu\",\"lat\":40.74,\"lon\":31.61},{\"name\":\"Burdur\",\"lat\":37.72,\"lon\":30.29},{\"name\":\"Bursa\",\"lat\":40.19,\"lon\":29.06},{\"name\":\"Çanakkale\",\"lat\":40.15,\"lon\":26.41},{\"name\":\"Çankırı\",\"lat\":40.6,\"lon\":33.62},{\"name\":\"Çorum\",\"lat\":40.55,\"lon\":34.95},{\"name\":\"Denizli\",\"lat\":37.77,\"lon\":29.09},{\"name\":\"Diyarbakır\",\"lat\":37.91,\"lon\":40.22},{\"name\":\"Düzce\",\"lat\":40.84,\"lon\":31.16},{\"name\":\"Edirne\",\"lat\":41.68,\"lon\":26.56},{\"name\":\"Elazığ\",\"lat\":38.68,\"lon\":39.22},{\"name\":\"Erzincan\",\"lat\":39.75,\"lon\":39.49},{\"name\":\"Erzurum\",\"lat\":39.9,\"lon\":41.27},{\"name\":\"Eskişehir\",\"lat\":39.77,\"lon\":30.52},{\"name\":\"Gaziantep\",\"lat\":37.06,\"lon\":37.38},{\"name\":\"Giresun\",\"lat\":40.91,\"lon\":38.39},{\"name\":\"Gümüşhane\",\"lat\":40.46,\"lon\":39.48},{\"name\":\"Hakkari\",\"lat\":37.57,\"lon\":43.74},{\"name\":\"Hatay\",\"lat\":36.2,\"lon\":36.16},{\"name\":\"Iğdır\",\"lat\":39.92,\"lon\":44.04},{\"name\":\"Isparta\",\"lat\":37.76,\"lon\":30.55},{\"name\":\"İstanbul\",\"lat\":41.01,\"lon\":28.97},{\"name\":\"İzmir\",\"lat\":38.42,\"lon\":27.14},{\"name\":\"Kahramanmaraş\",\"lat\":37.58,\"lon\":36.93},{\"name\":\"Karabük\",\"lat\":41.2,\"lon\":32.62},{\"name\":\"Karaman\",\"lat\":37.18,\"lon\":33.22},{\"name\":\"Kars\",\"lat\":40.6,\"lon\":43.1},{\"name\":\"Kastamonu\",\"lat\":41.38,\"lon\":33.78},{\"name\":\"Kayseri\",\"lat\":38.73,\"lon\":35.49},{\"name\":\"Kırıkkale\",\"lat\":39.85,\"lon\":33.51},{\"name\":\"Kırklareli\",\"lat\":41.73,\"lon\":27.23},{\"name\":\"Kırşehir\",\"lat\":39.15,\"lon\":34.16},{\"name\":\"Kilis\",\"lat\":36.72,\"lon\":37.12},{\"name\":\"Kocaeli\",\"lat\":40.77,\"lon\":29.94},{\"name\":\"Konya\",\"lat\":37.87,\"lon\":32.48},{\"name\":\"Kütahya\",\"lat\":39.42,\"lon\":29.98},{\"name\":\"Malatya\",\"lat\":38.36,\"lon\":38.31},{\"name\":\"Manisa\",\"lat\":38.61,\"lon\":27.43},{\"name\":\"Mardin\",\"lat\":37.31,\"lon\":40.73},{\"name\":\"Mersin\",\"lat\":36.8,\"lon\":34.63},{\"name\":\"Muğla\",\"lat\":37.22,\"lon\":28.37},{\"name\":\"Muş\",\"lat\":38.73,\"lon\":41.51},{\"name\":\"Nevşehir\",\"lat\":38.63,\"lon\":34.72},{\"name\":\"Niğde\",\"lat\":37.97,\"lon\":34.68},{\"name\":\"Ordu\",\"lat\":40.98,\"lon\":37.88},{\"name\":\"Osmaniye\",\"lat\":37.07,\"lon\":36.25},{\"name\":\"Rize\",\"lat\":41.02,\"lon\":40.52},{\"name\":\"Sakarya\",\"lat\":40.77,\"lon\":30.4},{\"name\":\"Samsun\",\"lat\":41.29,\"lon\":36.33},{\"name\":\"Siirt\",\"lat\":37.93,\"lon\":41.94},{\"name\":\"Sinop\",\"lat\":42.03,\"lon\":35.15},{\"name\":\"Sivas\",\"lat\":39.75,\"lon\":37.02},{\"name\":\"Şanlıurfa\",\"lat\":37.16,\"lon\":38.8},{\"name\":\"Şırnak\",\"lat\":37.52,\"lon\":42.46},{\"name\":\"Tekirdağ\",\"lat\":40.98,\"lon\":27.51},{\"name\":\"Tokat\",\"lat\":40.31,\"lon\":36.55},{\"name\":\"Trabzon\",\"lat\":41,\"lon\":39.72},{\"name\":\"Tunceli\",\"lat\":39.11,\"lon\":39.55},{\"name\":\"Uşak\",\"lat\":38.68,\"lon\":29.4},{\"name\":\"Van\",\"lat\":38.5,\"lon\":43.38},{\"name\":\"Yalova\",\"lat\":40.65,\"lon\":29.27},{\"name\":\"Yozgat\",\"lat\":39.82,\"lon\":34.81},{\"name\":\"Zonguldak\",\"lat\":41.45,\"lon\":31.79},{\"name\":\"Aksaray\",\"lat\":38.37,\"lon\":34.03},{\"name\":\"Bartın\",\"lat\":41.63,\"lon\":32.34},{\"name\":\"Ardahan\",\"lat\":41.11,\"lon\":42.7},{\"name\":\"Batman\",\"lat\":37.89,\"lon\":41.13},{\"name\":\"Bayburt\",\"lat\":40.26,\"lon\":40.23},{\"name\":\"Şabanözü\",\"lat\":40.48,\"lon\":33.28}]")
FIELDS='pressure_msl,cloud_cover,temperature_850hPa,temperature_2m,precipitation,rain,showers,snowfall,wind_speed_10m,snow_depth'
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
    rows=old.get('data',[])
    rows=rows if isinstance(rows,list) else [rows]
    return bool(sig and old.get('signature')==sig and rows and all(isinstance(p.get('hourly',{}).get('cloud_cover'),list) and isinstance(p.get('hourly',{}).get('pressure_msl'),list) for p in rows))
def run():
    signatures={m:metadata(m) for m in MODELS}
    # Exact forecasts for all 81 provinces plus the existing district shortcut.
    for m,sig in signatures.items():
        path=ROOT/(m+'-cities.json');old=read(path)
        if fresh(old,sig) or (not sig and stamp()-old.get('at',0)<3*3600000):continue
        try:
            reserve(len(CITIES)*2);data=[]
            for i in range(0,len(CITIES),20):
                batch=CITIES[i:i+20]
                rows=fetch([(p['lat'],p['lon']) for p in batch],m,DETAIL,True)
                for p,x in zip(batch,rows):x['name']=p['name']
                data.extend(rows);time.sleep(2)
            end=metadata(m)
            if len(data)!=len(CITIES):raise ValueError('Incomplete city set')
            atomic(path,dict(model=m,at=stamp(),signature=sig if end==sig else None,data=data));publish(path)
        except urllib.error.HTTPError as e:
            if e.code==429:raise
            print('Cities',m,str(e),flush=True)
        except Exception as e:print('Cities',m,str(e),flush=True)
    # All of Turkey is prioritized over the wide-area grid.
    for region,(la,lo,step,rows,cols) in REGIONS.items():
        for m,sig in signatures.items():
            path=ROOT/(m+'-'+region+'.json');old=read(path)
            same_grid=old.get('grid')==[la,lo,step,rows,cols]
            if same_grid and (fresh(old,sig) or (not sig and stamp()-old.get('at',0)<6*3600000)):continue
            points=[(round(la+y*step,4),round(lo+x*step,4)) for y in range(rows) for x in range(cols)]
            # Hold an existing map when the current run cannot be identified.
            if same_grid and not sig and old and all(isinstance(p.get('hourly',{}).get('cloud_cover'),list) for p in old.get('data',[])):continue
            try:
                reserve(len(points));data=[]
                for i in range(0,len(points),25):
                    data.extend(fetch(points[i:i+25],m));time.sleep(2)
                if len(data)!=len(points):raise ValueError('Partial grid')
                if not all(isinstance(p.get('hourly',{}).get('cloud_cover'),list) and any(isinstance(v,(int,float)) for v in p['hourly']['cloud_cover']) for p in data):raise ValueError('Missing cloud cover')
                end=metadata(m)
                if sig and end and sig!=end:raise ValueError('Run changed while collecting grid; keep last complete run')
                atomic(path,dict(model=m,region=region,at=stamp(),signature=sig if sig==end else None,grid=[la,lo,step,rows,cols],data=data));publish(path)
            except urllib.error.HTTPError as e:
                print(m,region,str(e),flush=True)
                if e.code==429:raise
            except Exception as e:print(m,region,str(e),flush=True)
try:run()
finally:savebudget()
