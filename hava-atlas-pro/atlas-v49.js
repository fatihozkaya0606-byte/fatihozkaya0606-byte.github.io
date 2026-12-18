'use strict';
/* V49 reference design, independent of the forecast publisher. */
(function(){
const el=id=>document.getElementById(id);
const nav=document.createElement('nav');nav.className='atlasQuick';nav.setAttribute('aria-label','Hızlı harita katmanları');
nav.innerHTML='<button id="quickSat" class="active">◈ Uydu (Canlı)</button><button id="quickRadar">◉ Radar</button><button data-quick="rain">♧ Yağış</button><button data-quick="snowfall">❄ Kar</button><button data-quick="temperature_2m">♨ Sıcaklık</button><button data-quick="wind_speed_10m">≋ Rüzgâr</button>';
document.querySelector('.tabbar').after(nav);
const choice=document.createElement('select');choice.id='atlasLiveChoice';choice.setAttribute('aria-label','Canlı gözlem süresi');choice.innerHTML='<option value="">● 6 Saat (Canlı)</option><option value="sat">Uydu · 6 saat</option><option value="radar">Radar tahmini · +2 saat</option><option value="radarPast">Radar geçmişi · 2 saat</option><option value="forecast">Model tahmini</option>';document.querySelector('#playerDock .timehead').append(choice);

snow.stops=[0,.05,.15,.3,.6,1.2,2.5,5,10,20];snow.colors=['#ab7ce8','#ab7ce8','#9752db','#752ac7','#631ea7','#481480','#34106d','#501063','#b028a0','#f347c5'];cfg.winter_snow={...snow,title:'Kışa Genel Bakış'};
cfg.rain.stops=[0,.1,.25,.5,1,1.75,2.5,4,6,8,10,15,25,40,60];cfg.rain.colors=['#70dff9','#70dff9','#36a7fa','#245ee2','#164fae','#12913a','#24ce36','#a0ed0b','#eaff1f','#ff9720','#ef321c','#c5122d','#9e1045','#810d65','#500b59'];
for(let k of ['accum','snow_depth']){cfg[k].stops=[0,.1,1,5,10,20,30,40,50];cfg[k].colors=['#E7D9FF','#E7D9FF','#CFA8FF','#9B59FF','#7A1CFF','#C400FF','#FF4FCF','#FFD2F3','#FFF0FA']}
const atlasOldPrecipAlpha=atlasPrecipAlpha;
atlasPrecipAlpha=function(kind,v,max){let a=atlasOldPrecipAlpha(kind,v,max);if(kind==='snowfall'||kind==='rain')return Math.min(max,Math.round(a+(max-a)*.92));return a};
// Additional maps computed only from the selected model's existing data; no network or run mutation.
const atlasNewLayers={
 rain6:{title:'6 saat toplam yağış',unit:'mm',stops:[.1,1,3,5,10,20,40,60,100],colors:['#35e85d','#00bd47','#008e42','#97d600','#ffe231','#ffab19','#f66c1b','#e62736','#8d0032']},
 rain12:{title:'12 saat toplam yağış',unit:'mm'},rain24:{title:'24 saat toplam yağış',unit:'mm'},rain72:{title:'72 saat toplam yağış',unit:'mm'},
 mixrisk:{title:'Karla karışık yağış (modelde birlikte)',unit:'sınıf',stops:[1],colors:['#c856e8']},
 blizzardrisk:{title:'Tipi potansiyeli (kar + rüzgâr)',unit:'sınıf',stops:[1,2,3],colors:['#ad8be9','#7851d0','#bd176f']},
 frostrisk:{title:'Don potansiyeli',unit:'°C',stops:[-40,-20,-10,-5,-2,0],colors:['#5a198a','#4933b9','#175cda','#3e9ce8','#80ccf7','#b5e8ff']},
 snowloss:{title:'24 sa kar örtüsü azalması',unit:'cm',stops:[.1,1,2,5,10,20,40],colors:['#e1f0ff','#91c8ee','#42a1c9','#008ca0','#00746b','#ffaf31','#d24d28']},
 heatthreshold:{title:'Yüksek sıcaklık (≥30°C)',unit:'°C',stops:[30,33,36,39,42,45],colors:['#ffdb42','#ffac28','#f67a22','#df3433','#b71544','#680b42']},
 coldthreshold:{title:'Düşük sıcaklık (≤0°C)',unit:'°C',stops:[-40,-30,-20,-10,-5,0],colors:['#4e165f','#6433a1','#414ac4','#1c6bd2','#58a8ea','#b5e8ff']},
 daymin:{title:'Son 24 sa en düşük 2 m sıcaklık (model saatleri)',unit:'°C'},
 daymax:{title:'Son 24 sa en yüksek 2 m sıcaklık (model saatleri)',unit:'°C'}
};
for(const k of ['rain12','rain24','rain72'])Object.assign(atlasNewLayers[k],{stops:atlasNewLayers.rain6.stops,colors:atlasNewLayers.rain6.colors});
for(const k of ['daymin','daymax'])Object.assign(atlasNewLayers[k],{stops:cfg.temperature_2m.stops,colors:cfg.temperature_2m.colors});
const atlasExtraGroup=document.createElement('optgroup');atlasExtraGroup.label='Gelişmiş model haritaları';
for(const [k,v] of Object.entries(atlasNewLayers)){cfg[k]=v;atlasExtraGroup.append(new Option(v.title,k))}
el('layer').append(atlasExtraGroup);
// Reference menu order, preserving all real layer keys and existing availability checks.
const atlasReferenceMenu=el('layer');
const atlasReferenceOrder=['winter','winter_snow','pressure_msl','geopotential_500hPa','temperature_850hPa','temperature_2m','temperature_grid','precip_accum','wind_speed_10m','snow_depth','snowfall','accum','rain','cloud_cover'];
for(const key of atlasReferenceOrder){let option=[...atlasReferenceMenu.options].find(o=>o.value===key);if(option)atlasReferenceMenu.insertBefore(option,atlasExtraGroup)}
const atlasReferenceNames={daymin:'2 m Minimum Sıcaklık (son 24 sa)',daymax:'2 m Maksimum Sıcaklık (son 24 sa)',rain24:'Toplam Yağış – 24 saat',rain6:'Toplam Yağış – 6 saat',rain12:'Toplam Yağış – 12 saat',rain72:'Toplam Yağış – 72 saat'};
for(const [key,name] of Object.entries(atlasReferenceNames)){let option=[...atlasExtraGroup.children].find(o=>o.value===key);if(option)option.textContent=name}
for(const key of ['daymin','daymax','rain24','rain6','rain12','rain72'].reverse()){let option=[...atlasExtraGroup.children].find(o=>o.value===key);if(option)atlasExtraGroup.prepend(option)}
const atlasReferenceUnavailable=document.createElement('optgroup');atlasReferenceUnavailable.label='Kaynak alanı henüz mevcut değil';
for(const name of ['2 m Çiğ Noktası','Rüzgar Esintisi','En Yüksek Rüzgar Hızı','CAPE','Toplu Kesme (rüzgâr shear)','Konveksiyon Genel Bakışı','Süper Hücre Bileşimi']){let o=new Option(name);o.disabled=true;atlasReferenceUnavailable.append(o)}
atlasReferenceMenu.append(atlasReferenceUnavailable);
const atlasBaseFields=fields;
let atlasDerivedCache=new Map(),atlasDerivedRaw=null,atlasDerivedRun=null;
function atlasWindowFrames(t,k,available,run,modelName){
 const hours=/^rain(6|12|24|72)$/.test(k)?Number(k.slice(4)):['snowloss','daymin','daymax'].includes(k)?24:0;
 if(!hours)return null;
 const ms=x=>Date.parse(x+'+03:00'),end=ms(t),start=end-hours*3600000,runMs=run?Date.parse(run+'Z'):NaN,precip=k.startsWith('rain');
 if(!Number.isFinite(end))return null;
 const ordered=available.map(t=>({t,ms:ms(t)})).filter(x=>Number.isFinite(x.ms)).sort((a,b)=>a.ms-b.ms);
 if(precip&&Number.isFinite(runMs)&&ordered.length&&ordered[0].ms>runMs)ordered.unshift({t:null,ms:runMs});
 let first=ordered.findIndex(x=>x.ms===start),last=ordered.findIndex(x=>x.ms===end);if(first<0||last<=first)return null;
 for(let z=first+1;z<=last;z++){let dt=(ordered[z].ms-ordered[z-1].ms)/3600000,h=(ordered[z].ms-runMs)/3600000,max=modelName==='gfs_seamless'?(h<=240?3:6):6;if(dt<=0||dt>max)return null}
 return ordered.slice(first,last+1);
}
function atlasWindowLayer(k){return /^rain(6|12|24|72)$/.test(k)||['snowloss','daymin','daymax'].includes(k)}
function atlasWindowIndexes(k){return times.map((t,j)=>atlasWindowFrames(t,k,times,raw?.run||activeRun,model)?j:-1).filter(j=>j>=0)}
function atlasWindowIndex(n,k){if(!atlasWindowLayer(k)||raw?.world)return n;let valid=atlasWindowIndexes(k);return valid.length?(valid.find(j=>j>=n)??valid.at(-1)):n}
function atlasDerivedAt(t,k){
 let n=grid[3]*grid[4],out=new Float32Array(n);out.fill(NaN);
 if(isAI())return out;
 const clear=-99999,tf=atlasBaseFields(t,'temperature_2m');
 if(k==='frostrisk'||k==='coldthreshold'||k==='heatthreshold'){for(let j=0;j<n;j++)if(Number.isFinite(tf[j]))out[j]=(k==='heatthreshold'?tf[j]>=30:tf[j]<=0)?tf[j]:clear;return out}
 if(k==='mixrisk'||k==='blizzardrisk'){let s=atlasBaseFields(t,'snowfall'),r=atlasBaseFields(t,'rain'),w=atlasBaseFields(t,'wind_speed_10m');for(let j=0;j<n;j++){if(k==='mixrisk'){if(Number.isFinite(s[j])&&Number.isFinite(r[j]))out[j]=s[j]>=.05&&r[j]>=.1?1:clear}else if(Number.isFinite(s[j])&&Number.isFinite(w[j]))out[j]=s[j]>=.1&&w[j]>=35?(w[j]>=60?3:w[j]>=45?2:1):clear}return out}
 if(raw?.world)return out;
 const ordered=atlasWindowFrames(t,k,times,raw?.run||activeRun,model);if(!ordered)return out;
 if(k==='snowloss'){let a=atlasBaseFields(ordered[0].t,'snow_depth'),b=atlasBaseFields(t,'snow_depth');for(let j=0;j<n;j++)if(Number.isFinite(a[j])&&Number.isFinite(b[j]))out[j]=a[j]-b[j]>=.1?a[j]-b[j]:clear;return out}
 for(let z=0;z<ordered.length;z++){let dt=z===0?0:(ordered[z].ms-ordered[z-1].ms)/3600000;if(k.startsWith('rain')&&z===0)continue;let a=atlasBaseFields(ordered[z].t,k.startsWith('rain')?'precipitation':'temperature_2m');for(let j=0;j<n;j++){let v=a[j];if(!Number.isFinite(v)){out[j]=NaN;continue}if(k.startsWith('rain'))out[j]=z===1?v*dt:Number.isFinite(out[j])?out[j]+v*dt:NaN;else out[j]=z===0?v:Number.isFinite(out[j])?(k==='daymin'?Math.min(out[j],v):Math.max(out[j],v)):NaN}}
 return out
}
fields=function(t,k){if(!atlasNewLayers[k])return atlasBaseFields(t,k);if(atlasDerivedRaw!==raw||atlasDerivedRun!==activeRun){atlasDerivedCache.clear();atlasDerivedRaw=raw;atlasDerivedRun=activeRun}let key=[t,k,...grid].join('|');if(!atlasDerivedCache.has(key)){if(atlasDerivedCache.size>=5)atlasDerivedCache.delete(atlasDerivedCache.keys().next().value);atlasDerivedCache.set(key,atlasDerivedAt(t,k))}return atlasDerivedCache.get(key)};
const atlasBaseAvailability=updateLayerAvailability;
updateLayerAvailability=function(){atlasBaseAvailability();for(const o of atlasExtraGroup.children)o.disabled=isAI()||!!raw?.world&&['rain6','rain12','rain24','rain72','snowloss','daymin','daymax'].includes(o.value);if(atlasNewLayers[layer]&&[...atlasExtraGroup.children].find(o=>o.value===layer)?.disabled){layer='temperature_2m';el('layer').value=layer;legend();draw()}};
const atlasOriginalColor=color;
color=function(k,v){if(k==='rain'||k==='snowfall'){if(!Number.isFinite(v)||v<(k==='rain'?.1:.05))return null;const p=cfg[k];let n=1;while(n<p.stops.length-1&&v>=p.stops[n+1])n++;return p.colors[n]}if(atlasNewLayers[k]&&(v< -1000||k.startsWith('rain')&&v<.1||k==='snowloss'&&v<.1))return null;return atlasOriginalColor(k,v)};
const atlasBaseSlots=slots,atlasBaseSet=set,atlasBaseRender=render;
slots=function(){if(gridReady&&atlasWindowLayer(layer)&&!raw?.world)i=atlasWindowIndex(i,layer);atlasBaseSlots();if(atlasWindowLayer(layer)&&!raw?.world){let allowed=new Set(atlasWindowIndexes(layer));for(let b of el('slots').children){if(b.dataset.idx==='unavailable')continue;if(!allowed.has(+b.dataset.idx)){b.disabled=true;b.title='Bu toplam için yeterli ardışık model saati yok'}}}};
set=function(n){if(gridReady&&atlasWindowLayer(layer)&&!raw?.world)n=atlasWindowIndex(Math.max(0,Math.min(times.length-1,n)),layer);return atlasBaseSet(n)};
render=function(){if(gridReady&&atlasWindowLayer(layer)&&!raw?.world){let next=atlasWindowIndex(i,layer);if(next!==i)i=next}return atlasBaseRender()};
const atlasBaseDraw=draw;
draw=function(){atlasBaseDraw();if(!atlasNewLayers[layer]||!gridReady||atlasRadarMode)return;let k=layer,values=fields(times[i],k),has=values.some(Number.isFinite);let info=el('legend');if(!info.querySelector('.atlasDerivedNote')){let n=document.createElement('div');n.className='atlasDerivedNote';n.style.cssText='font-size:10px;color:#b9d9f5;padding:3px';n.textContent=k==='mixrisk'?'Mor: aynı model hücresinde kar ve yağmur birlikte; kesin sulu kar türü değildir.':k==='blizzardrisk'?'Kar ≥0,1 cm/sa ve rüzgâr ≥35/45/60 km/sa; resmi tipi uyarısı değildir.':k==='snowloss'?'Net örtü azalması; erime, sıkışma veya sürüklenme ayrılmaz.':k.startsWith('rain')?'Seçili saate kadar olan toplam sıvı eşdeğer yağış; ilk tam aralığa otomatik geçilir.':k==='daymin'||k==='daymax'?'Son 24 sa mevcut model saatleri; gerçek saatlik ekstrem olmayabilir.':'Seçili saat ve sıcaklık eşiği; dalga süresi ya da resmi uyarı değildir.';if(!has)n.textContent+=' · Yeterli veri yok.';info.append(n)}};
const originalLegend=legend;
function atlasRateTicks(c){return c.stops.slice(1).map((v,i,a)=>a.length>8&&i%2===1&&i!==a.length-1?'':String(v).replace('.',',')+(i===a.length-1?'+':''))}
function atlasRateCaption(){if(model!=='ecmwf_ifs025')return '';return '<div style="font-size:10px;color:#45484d;margin-top:2px">'+(atlasInstantMode(times[i])?'Anlık ECMWF yağış hızı · <span style="color:#a31bac">■</span> Karla karışık / buz':'Mevcut aralık ortalaması · anlık alan varsa otomatik geçer')+'</div>'}
legend=function(){if(atlasRadarMode){radarPhaseLegend();return}if(layer==='snowfall'){el('legend').innerHTML='<b>❄ Saatlik kar şiddeti (cm/sa)</b>'+scaleHTML(atlasRateTicks(snow),snow.colors.slice(1))+'<div class="atlasLegendChips"><span>Hafif</span><span>Orta</span><span>Yoğun</span></div>'+atlasRateCaption();return}if(!['winter','winter_snow'].includes(layer)){originalLegend();if(layer==='rain')el('legend').insertAdjacentHTML('beforeend',atlasRateCaption());return}let chip=(color,label)=>'<span><i style="background:'+color+'"></i>'+label+'</span>';el('legend').innerHTML='<div class="atlasLegendPair"><div><b>♧ Yağmur (mm/sa)</b>'+scaleHTML(atlasRateTicks(cfg.rain),cfg.rain.colors.slice(1))+'</div><div><b>❄ Kar (cm/sa)</b>'+scaleHTML(atlasRateTicks(snow),snow.colors.slice(1))+'</div></div><button type="button" id="atlasSnowTotalLegend"><b>❄ Yerde biriken kar (cm)</b>'+scaleHTML(cfg.snow_depth.stops.slice(1).map((v,i,a)=>i===a.length-1?'50+':String(v).replace('.',',')),cfg.snow_depth.colors.slice(1))+'</button><div class="atlasLegendChips">'+chip(cfg.rain.colors[1],'Yağmur (Hafif)')+chip(cfg.rain.colors[4],'Yağmur (Orta)')+chip(cfg.rain.colors[6],'Yağmur (Kuvvetli)')+chip(snow.colors[1],'Kar (Hafif)')+chip(snow.colors[2],'Kar (Orta)')+chip(snow.colors[3],'Kar (Yoğun)')+'</div>';el('legend').insertAdjacentHTML('beforeend',atlasRateCaption());el('atlasSnowTotalLegend').disabled=isAI();el('atlasSnowTotalLegend').onclick=()=>selectLayer('snow_depth')};
function selectLayer(k){if(atlasRadarMode)closeRadar();let option=[...el('layer').options].find(o=>o.value===k);if(!option||option.disabled)return;stop();el('layer').value=k;el('layer').dispatchEvent(new Event('change'));sync()}
function sync(){for(let b of nav.querySelectorAll('[data-quick]')){b.classList.toggle('active',!atlasRadarMode&&b.dataset.quick===layer);let option=[...el('layer').options].find(o=>o.value===b.dataset.quick);b.disabled=!!option?.disabled}el('quickSat').classList.toggle('active',!atlasRadarMode&&satMode==='satellite'&&['winter','winter_snow'].includes(layer));el('quickRadar').classList.toggle('active',atlasRadarMode)}
// Center GPS and selected districts at a useful local scale, even if already on screen.
function atlasLocalFocus(v,p){let dx=Math.min(1.2,(v[1]-v[0])/2),dy=Math.min(.85,(v[3]-v[2])/2);return clampView([p.lon-dx,p.lon+dx,p.lat-dy,p.lat+dy])}
atlasLocationView=atlasLocalFocus;
el('maploc').onclick=()=>requestGps();
const atlasTempTools=document.createElement('div');atlasTempTools.className='atlasTempTools';atlasTempTools.hidden=true;atlasTempTools.style.cssText='position:absolute;right:7px;top:8px;z-index:5;display:none;flex-direction:column;gap:5px';
const atlasTempWrap=document.querySelector('.canvaswrap');atlasTempWrap.append(atlasTempTools);
function atlasToolButton(symbol,title,action){const b=document.createElement('button');b.type='button';b.textContent=symbol;b.title=title;b.setAttribute('aria-label',title);b.style.cssText='width:32px;height:32px;border:1px solid #32caff;border-radius:9px;background:linear-gradient(#07518b,#031329);color:white;box-shadow:0 0 4px #009dff80;font-size:19px;padding:0';b.onclick=action;atlasTempTools.append(b);return b}
atlasToolButton('▱','Harita katmanları',()=>el('satelliteButton').click());atlasToolButton('◎','Konuma git',()=>el('maploc').click()).style.borderColor='#ffe444';atlasToolButton('+','Yakınlaştır',()=>el('plus').click());atlasToolButton('−','Uzaklaştır',()=>el('minus').click());atlasToolButton('⛶','Haritayı büyüt',()=>{if(document.fullscreenElement){document.exitFullscreen?.();return}if(atlasTempWrap.requestFullscreen){atlasTempWrap.requestFullscreen().catch(()=>{atlasTempWrap.scrollIntoView({block:'start'});});}else atlasTempWrap.scrollIntoView({block:'start'});});
function atlasSyncTempPreview(){let on=!atlasRadarMode&&atlasEuropeTemperature(layer);atlasTempTools.hidden=!on;atlasTempTools.style.display=on?'flex':'none';}
const originalRender=render;render=function(){originalRender();if(atlasRadarMode)radarUI();sync();atlasSyncTempPreview();atlasScheduleFit()};
/* V51: the player stays in normal flow beneath the grid, never on top of it.
   Budget real measured chrome first, then choose whole visible forecast rows. */
function atlasLayoutBudget(vh,chrome,preferred,minMap,row,gap,count,visibleRows=5){let minimumRows=Math.min(visibleRows,Math.max(1,count)),target=Math.min(visibleRows,Math.max(minimumRows,count)),grid=n=>n*row+Math.max(0,n-1)*gap+2;let rows=target;while(rows>minimumRows&&vh-chrome-grid(rows)<minMap)rows--;let map=Math.max(minMap,Math.min(preferred,Math.floor(vh-chrome-grid(rows))));return {rows,map,grid:grid(rows)}}
let atlasFitting=false,atlasFitRAF=0;
function atlasScheduleFit(){if(atlasFitRAF)return;atlasFitRAF=requestAnimationFrame(()=>{atlasFitRAF=0;fitPlayer()})}
fitPlayer=function(){if(atlasFitting)return;let slots=el('slots'),wrap=document.querySelector('.canvaswrap');if(!slots||!wrap)return;atlasFitting=true;try{let row=slots.querySelector('button')?.offsetHeight||28,gap=parseFloat(getComputedStyle(slots).rowGap)||2;let h=(row*7+gap*6+2)+'px';if(slots.style.maxHeight!==h)slots.style.maxHeight=h;wrap.style.removeProperty('height');document.body.style.paddingBottom='10px';}finally{atlasFitting=false}};
const atlasLayoutObserver=new ResizeObserver(atlasScheduleFit);
for(let node of [el('playerDock'),el('atlasPointChip'),el('legend'),document.querySelector('.selectors'),document.querySelector('.atlasQuick')])if(node)atlasLayoutObserver.observe(node);
window.addEventListener('resize',atlasScheduleFit);
const atlasSlotsOriginal=slots;slots=function(){let box=el('slots'),scroll=box.scrollTop;atlasSlotsOriginal();box.scrollTop=scroll;atlasScheduleFit()};

for(let b of nav.querySelectorAll('[data-quick]'))b.onclick=()=>selectLayer(b.dataset.quick);
el('quickSat').onclick=()=>{if(atlasRadarMode)closeRadar();el('satelliteMode').value='satellite';updateSatelliteControls();selectLayer('winter');el('atlasLiveButton').click()};
el('atlasLiveButton').textContent='◉ Canlı · Son 6 saat';el('atlasLiveButton').title='Gerçek uydu gözlem ekranını aç; harita model tahminidir';
choice.onchange=()=>{let v=choice.value;choice.value='';if(v==='sat'){if(atlasRadarMode)closeRadar();el('atlasLiveButton').click();}else if(v==='radar')openRadar('future');else if(v==='radarPast')openRadar('past');else if(v==='forecast')selectLayer('winter')};

/* V55: real radar tiles on the forecast canvas, with geographic reprojection. */
let frames=[],host='',idx=0,serial=0,playing=false,radarTimer=null,refreshTimer=null,radarStatus='',oldInfo='',oldLegendHeight=0,oldBadge='',radarPaintRAF=0;
const tiles=new Map();let radarHistory=[],radarMode='future',radarMotionCache=null,radarCloudCache=null,radarFrameReady=false;
function atlasRadarFrames(j,now){if(j.host!=='https://tilecache.rainviewer.com')throw Error('Radar sunucusu doğrulanamadı');let list=(j.radar?.past||[]).filter(x=>Number.isFinite(x.time)&&typeof x.path==='string'&&/^\/v2\/radar\/[a-zA-Z0-9_-]+$/.test(x.path)&&x.time*1000<=now+60000).sort((a,b)=>a.time-b.time);let last=list.at(-1)?.time;return list.filter(f=>f.time>=last-7200)}
function radarMerc(lat){return (1-Math.asinh(Math.tan(Math.max(-85.05112878,Math.min(85.05112878,lat))*Math.PI/180))/Math.PI)/2}
function radarInv(y){return Math.atan(Math.sinh(Math.PI*(1-2*y)))*180/Math.PI}
function radarTilePlan(bounds,width){let [west,south,east,north]=bounds;west=Math.max(-180,west);east=Math.min(180,east);south=Math.max(-85.05112878,south);north=Math.min(85.05112878,north);if(east<=west||north<=south)return {z:0,list:[]};let z=Math.max(0,Math.min(7,Math.ceil(Math.log2(width*360/(256*(east-west))))));for(;z>=0;z--){let n=2**z,xa=Math.max(0,Math.floor((west+180)/360*n)),xb=Math.min(n-1,Math.floor((east+180)/360*n)),ya=Math.max(0,Math.floor(radarMerc(north)*n)),yb=Math.min(n-1,Math.floor(radarMerc(south)*n));if((xb-xa+1)*(yb-ya+1)>9&&z>0)continue;let list=[];for(let y=ya;y<=yb;y++)for(let x=xa;x<=xb;x++)list.push({x,y,z});return {z,list}}return {z:0,list:[]}}
function radarURL(path,t,coverage=false){return host+path+'/256/'+t.z+'/'+t.x+'/'+t.y+(coverage?'/0/0_0.png':'/2/1_1.png')}
function radarQueuePaint(){if(radarPaintRAF||!atlasRadarMode)return;radarPaintRAF=requestAnimationFrame(()=>{radarPaintRAF=0;if(atlasRadarMode)draw()})}
let radarRequestTimes=[],radarTileQueue=[],radarTileActive=0,radarTileWake=null,radarRetryUntil=0,radarTileIssue='';
function radarQuotaDelay(now,times,limit=60){while(times.length&&times[0]<=now-60000)times.shift();return times.length>=limit?Math.max(1,times[0]+60000-now):0}
function radarPumpTiles(){
 clearTimeout(radarTileWake);radarTileWake=null;
 if(!atlasRadarMode){for(let q of radarTileQueue)if(q.e.state==='queued')tiles.delete(q.url);radarTileQueue=[];return}
 let now=Date.now(),delay=Math.max(radarRetryUntil-now,radarQuotaDelay(now,radarRequestTimes));
 if(delay>0){if(radarTileQueue.length){radarTileIssue='Radar sunucusu istek sınırı · '+Math.ceil(delay/1000)+' sn';radarTileWake=setTimeout(radarPumpTiles,delay+100);radarQueuePaint()}return}
 while(radarTileActive<4&&radarTileQueue.length&&!radarQuotaDelay(Date.now(),radarRequestTimes)&&Date.now()>=radarRetryUntil){
  let {url,e}=radarTileQueue.shift();if(tiles.get(url)!==e)continue;
  e.state='loading';radarTileActive++;radarRequestTimes.push(Date.now());
  (async()=>{let objectURL=null;try{
    let res=await fetch(url,{cache:'force-cache',signal:AbortSignal.timeout(15000)});
    if(!res.ok){if(res.status===429){let retry=Number(res.headers.get('Retry-After'));radarRetryUntil=Date.now()+Math.max(60000,Number.isFinite(retry)?retry*1000:60000)}throw Error('HTTP '+res.status)}
    let blob=await res.blob();if(!blob.type.startsWith('image/')||blob.size===0)throw Error('Görüntü yanıtı geçersiz');
    objectURL=URL.createObjectURL(blob);
    await new Promise((resolve,reject)=>{e.img.onload=resolve;e.img.onerror=()=>reject(Error('PNG açılamadı'));e.img.src=objectURL});
    if(!e.img.naturalWidth)throw Error('PNG boş');e.state='ready';radarTileIssue='';
   }catch(err){e.state='error';e.error=err.message||'Bağlantı hatası';radarTileIssue=e.error;if(!/^HTTP |Görüntü yanıtı/.test(e.error)&&Date.now()>=radarRetryUntil&&!radarQuotaDelay(Date.now(),radarRequestTimes)){try{radarRequestTimes.push(Date.now());await new Promise((resolve,reject)=>{let t=setTimeout(()=>reject(Error('PNG zaman aşımı')),10000);e.img.onload=()=>{clearTimeout(t);resolve()};e.img.onerror=()=>{clearTimeout(t);reject(Error('PNG yüklenemedi'))};e.img.src=url});if(e.img.naturalWidth)e.state='ready'}catch(x){e.error=x.message;radarTileIssue=e.error}}}
   finally{if(objectURL)URL.revokeObjectURL(objectURL);e.at=Date.now();radarTileActive--;radarQueuePaint();radarPumpTiles()}
  })();
 }
 if(radarTileQueue.length&&radarTileActive<4){let wait=Math.max(1,radarRetryUntil-Date.now(),radarQuotaDelay(Date.now(),radarRequestTimes));radarTileWake=setTimeout(radarPumpTiles,wait+100)}
}
function radarTile(url){let e=tiles.get(url);if(e&&!(e.state==='error'&&Date.now()-e.at>120000))return e;if(tiles.size>=240){let first=[...tiles].find(([k,v])=>v.state==='ready'||v.state==='error')?.[0];if(first)tiles.delete(first)}let img=new Image();e={img,state:'queued',at:Date.now()};tiles.set(url,e);radarTileQueue.push({url,e});if(!radarTileWake)radarPumpTiles();return e}
function radarDrawTile(img,t,P,w,h,target=ctx){let n=2**t.z,left=P.x(t.x/n*360-180),right=P.x((t.x+1)/n*360-180),top=P.y(radarInv(t.y/n)),bottom=P.y(radarInv((t.y+1)/n));if(right<=0||left>=w||bottom<=0||top>=h)return;let start=Math.max(0,Math.floor(top)),end=Math.min(h,Math.ceil(bottom)),sx=img.naturalWidth,sy=img.naturalHeight;for(let yy=start;yy<end;yy+=2){let a=Math.max(top,yy),b=Math.min(bottom,yy+2),u=Math.max(0,Math.min(sy,(radarMerc(P.lat(a))*n-t.y)*sy)),v=Math.max(0,Math.min(sy,(radarMerc(P.lat(b))*n-t.y)*sy));if(b>a&&v>u)target.drawImage(img,0,u,sx,v-u,left,a,right-left,b-a)}}
function radarFutureTimeline(last,now){if(!last||!Number.isFinite(last.time)||now-last.time*1000>30*60000||last.time*1000>now+60000)return [];let start=Math.floor(now/60000)*60;return Array.from({length:13},(_,i)=>({time:start+i*600,estimated:true,lead:(start+i*600-last.time)/60}))}
function radarMotionEstimate(a,b,w,h){let best=-Infinity,bx=0,by=0,base=-Infinity;let energyA=0,energyB=0;for(let k=0;k<a.length;k++){energyA+=a[k]*a[k];energyB+=b[k]*b[k]}if(energyA<3&&energyB<3)return {dx:0,dy:0,score:1,empty:true};if(energyA<3||energyB<3)return null;let bound=6;for(let dy=-bound;dy<=bound;dy++)for(let dx=-bound;dx<=bound;dx++){let ab=0,aa=0,bb=0;for(let y=bound;y<h-bound;y++)for(let x=bound;x<w-bound;x++){let v=a[(y-dy)*w+x-dx],z=b[y*w+x];ab+=v*z;aa+=v*v;bb+=z*z}if(aa<1||bb<1)continue;let score=ab/Math.sqrt(aa*bb);if(!dx&&!dy)base=score;score-=.0015*(dx*dx+dy*dy);if(score>best){best=score;bx=dx;by=dy}}if(best<.50||Math.abs(bx)===bound||Math.abs(by)===bound)return null;return {dx:bx,dy:by,score:best,empty:false}}
function radarRegionalFlow(a,b,w,h){let nx=Math.max(3,Math.round(w/12)),ny=Math.max(3,Math.round(h/12)),nodes=[],bound=8,rad=7;for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){let x=Math.round(i*(w-1)/(nx-1)),y=Math.round(j*(h-1)/(ny-1)),energy=0;for(let v=-rad;v<=rad;v++)for(let u=-rad;u<=rad;u++){let xx=x+u,yy=y+v;if(xx>=0&&xx<w&&yy>=0&&yy<h)energy+=b[yy*w+xx]**2}if(energy<.8)continue;function cost(dx,dy){let ab=0,aa=0,bb=0,n=0;for(let v=-rad;v<=rad;v++)for(let u=-rad;u<=rad;u++){let xx=x+u,yy=y+v,px=xx-dx,py=yy-dy;if(xx<0||xx>=w||yy<0||yy>=h||px<0||py<0||px>w-1||py>h-1)continue;let ix=Math.floor(px),iy=Math.floor(py),fx=px-ix,fy=py-iy,x1=Math.min(w-1,ix+1),y1=Math.min(h-1,iy+1),p=(a[iy*w+ix]*(1-fx)+a[iy*w+x1]*fx)*(1-fy)+(a[y1*w+ix]*(1-fx)+a[y1*w+x1]*fx)*fy,q=b[yy*w+xx];ab+=p*q;aa+=p*p;bb+=q*q;n++}return n<60||aa<.4||bb<.4?Infinity:1-ab/Math.sqrt(aa*bb)+.00015*(dx*dx+dy*dy)}let best=Infinity,dx=0,dy=0;for(let v=-bound;v<=bound;v++)for(let u=-bound;u<=bound;u++){let c=cost(u,v);if(c<best){best=c;dx=u;dy=v}}if(best>.30||Math.abs(dx)===bound||Math.abs(dy)===bound)continue;for(let step of [.5,.25]){let ox=dx,oy=dy;for(let v=-1;v<=1;v++)for(let u=-1;u<=1;u++){let xx=ox+u*step,yy=oy+v*step,c=cost(xx,yy);if(c<best){best=c;dx=xx;dy=yy}}}nodes.push({x,y,dx,dy,confidence:1-best})}return {nodes,w,h}}
function radarRegionalAt(f,x,y){let near=[];for(let n of f.nodes){let d=(n.x-x)**2+(n.y-y)**2;if(d<=36*36)near.push([d,n])}near.sort((a,b)=>a[0]-b[0]);let u=0,v=0,sum=0;for(let [d,n] of near.slice(0,4)){let q=n.confidence/Math.max(4,d);u+=q*n.dx;v+=q*n.dy;sum+=q}return sum?[u/sum,v/sum]:null}
function radarAdvect(m,lead){let factor=lead/m.interval;if(m.cachedLead===lead)return m.output;let c=m.output,x=c.getContext('2d'),w=c.width,h=c.height,o=m.image.data,a=m.premul,vec=m.vectors,tmp=new Float32Array(4);for(let y=0;y<h;y++)for(let j=0;j<w;j++){let k=y*w+j,p=k*4;if(!vec.valid[k]){o[p]=o[p+1]=o[p+2]=o[p+3]=0;continue}let sx=j-vec.dx[k]*factor,sy=y-vec.dy[k]*factor;atlasSampleRGBA(a,w,h,sx,sy,tmp);let alpha=tmp[3];o[p+3]=alpha;if(alpha>0){let inv=255/alpha;for(let q=0;q<3;q++)o[p+q]=tmp[q]*inv}else o[p]=o[p+1]=o[p+2]=0}x.putImageData(m.image,0,0);m.cachedLead=lead;return c}
function radarSourceHasEcho(c){try{let x=c.getContext('2d',{willReadFrequently:true}),a=x.getImageData(0,0,c.width,c.height).data;for(let j=3;j<a.length;j+=4)if(a[j]>8)return true;return false}catch(e){return null}}
function radarRaster(frame,plan,P,w,h){let c=document.createElement('canvas');c.width=w;c.height=h;let cx=c.getContext('2d',{willReadFrequently:true}),ready=0,errors=0;for(let t of plan.list){let e=radarTile(radarURL(frame.path,t));if(e.state==='ready'){radarDrawTile(e.img,t,P,w,h,cx);ready++}else if(e.state==='error')errors++}return {c,ready,errors}}
function radarCloud(P,w,h,f){if(!gridReady||!times.length||isAI())return false;let t=null,dist=Infinity;for(let x of times){let d=Math.abs(Date.parse(x+'+03:00')-f.time*1000);if(d<dist){dist=d;t=x}}if(!t||dist>3*3600000)return false;let key=[model,activeRun,t,...view,w,h].join('|');if(radarCloudCache?.key!==key){let a=fields(t,'cloud_cover'),c=document.createElement('canvas');c.width=160;c.height=Math.max(32,Math.round(160*h/w));let cx=c.getContext('2d'),image=cx.createImageData(c.width,c.height),validCount=0;for(let y=0;y<c.height;y++)for(let x=0;x<c.width;x++){let v=interp(a,P.lat((y+.5)*h/c.height),P.lon((x+.5)*w/c.width));if(!Number.isFinite(v))continue;validCount++;let p=(y*c.width+x)*4;image.data[p]=231;image.data[p+1]=241;image.data[p+2]=255;image.data[p+3]=Math.round(86*Math.pow(Math.max(0,Math.min(1,(v-10)/90)),1.7))}if(!validCount)return false;cx.putImageData(image,0,0);radarCloudCache={key,c}}ctx.drawImage(radarCloudCache.c,0,0,w,h);return true}
function radarBuildMotion(P,w,h,plan){let last=radarHistory.at(-1),prev=radarHistory.findLast(f=>last.time-f.time>=900&&last.time-f.time<=2400)||radarHistory.at(-2);if(!prev||!last||last.time-prev.time<300)return {error:'Hareket için yeterli gözlem yok'};let key=[prev.path,last.path,...view,w,h,plan.z].join('|');if(radarMotionCache?.key===key)return radarMotionCache;let lastRaster=radarRaster(last,plan,P,w,h),prevRaster=radarRaster(prev,plan,P,w,h);if(lastRaster.ready!==plan.list.length||prevRaster.ready!==plan.list.length)return {error:lastRaster.errors||prevRaster.errors?'Radar parçaları eksik; ileri tahmin yok':'Hareket için son radar kareleri yükleniyor'};try{let sw=192,sh=Math.max(48,Math.round(sw*h/w)),a=atlasFlowSignal(atlasSmallPixels(prevRaster.c,sw,sh),sw,sh),b=atlasFlowSignal(atlasSmallPixels(lastRaster.c,sw,sh),sw,sh),flow=radarRegionalFlow(a,b,sw,sh),energy=b.reduce((v,q)=>v+q*q,0),empty=energy<3;if(!flow.nodes.length&&!empty)return radarMotionCache={key,error:'Bölgesel radar hareketi hesaplanamadı'};let rw=Math.min(480,w),rh=Math.max(1,Math.round(rw*h/w)),output=document.createElement('canvas');output.width=rw;output.height=rh;let vectors={dx:new Float32Array(rw*rh),dy:new Float32Array(rw*rh),valid:new Uint8Array(rw*rh)},gx=new Float32Array(sw*sh),gy=new Float32Array(sw*sh),gv=new Uint8Array(sw*sh);for(let y=0;y<sh;y++)for(let x=0;x<sw;x++){let d=radarRegionalAt(flow,x,y),k=y*sw+x;if(d){gx[k]=d[0];gy[k]=d[1];gv[k]=1}}for(let y=0;y<rh;y++)for(let x=0;x<rw;x++){let k=y*rw+x,j=Math.min(sh-1,Math.round(y*(sh-1)/Math.max(1,rh-1)))*sw+Math.min(sw-1,Math.round(x*(sw-1)/Math.max(1,rw-1)));vectors.dx[k]=gx[j]*rw/sw;vectors.dy[k]=gy[j]*rh/sh;vectors.valid[k]=gv[j]}return radarMotionCache={key,output,image:output.getContext('2d').createImageData(rw,rh),premul:atlasPremultiply(atlasSmallPixels(lastRaster.c,rw,rh)),vectors,c:lastRaster.c,interval:(last.time-prev.time)/60,last,empty,nodes:flow.nodes.length,moving:flow.nodes.filter(n=>Math.hypot(n.dx,n.dy)>.15).length}}catch(e){return radarMotionCache={key,error:'Radar görüntüsü işlenemedi: '+e.message}}}

/* Radar phase overlay: independent real ECMWF IFS world frames (0.5 degree
   sample). Preserve original alpha/echo footprint and raw motion input. */
let radarCloudEnabled=false,radarShowingModel=false,radarModelCache=null,radarPhaseEnabled=false,radarPhaseMeta=null,radarPhaseMetaAt=0,radarPhaseMetaPending=null,radarPhaseFrames=new Map(),radarPhasePending=new Map(),radarPhaseFailures=new Map(),radarPhaseStatus='',radarPhaseCanvas=null,radarPhaseMask=null;
const radarPhaseColors={1:[65,207,87],2:[15,156,55],3:[5,91,41],4:[202,165,255],5:[128,49,232],6:[225,20,205],7:[255,44,67],8:[255,159,32]};
function radarPhaseClass(s,r,t,t850){
 if(![s,r,t,t850].every(Number.isFinite)||s<0||r<0)return 0;
 if(s>=.05&&r>=.1)return 8;
 if(s>=.05&&t<=4&&t850<=3)return s>=5?7:s>=2?6:s>=.5?5:4;
 if(r>=.1&&s<.05&&t>=0)return r>=5?3:r>=1?2:1;
 return 0;
}
function radarPhaseInterval(meta,seconds){
 let run=Date.parse(meta.run+'Z'),hour=(seconds*1000-run)/3600000;
 if(!Number.isFinite(hour)||hour<0||hour>30)return null;
 let n=meta.steps.findIndex(h=>h>=hour&&h>0);if(n<0)return null;
 let end=meta.steps[n],start=n?meta.steps[n-1]:0;
 if(end-start>6||hour<start||end-hour>6)return null;
 return {end,start,key:meta.run+'|'+end}
}
let radarRegionalMeta=[],radarRegionalData=null,radarRegionalPending=null;
function radarPhaseRequestMeta(){
 if(radarPhaseMetaPending||Date.now()-radarPhaseMetaAt<120000)return;
 radarPhaseMetaAt=Date.now();
 radarPhaseMetaPending=(async()=>{try{
 let v=Math.floor(Date.now()/120000),items=await Promise.allSettled([json(worldRoot+'ecmwf-meta.json?radar='+v).then(m=>validateWorldMeta(m,'ecmwf_ifs025')),...['ecmwf-hd-long','ecmwf-early-long','ecmwf-europe-long'].map(async prefix=>{let m=await json(rawRoot+prefix+'-meta.json?radar='+v);if(!Number.isFinite(Date.parse(m.run+'Z'))||!Array.isArray(m.steps)||!m.steps.length||!Array.isArray(m.grid)||m.grid.length!==5||!m.grid.every(Number.isFinite)||!m.steps.every((x,i)=>Number.isInteger(x)&&x>=0&&(!i||x>m.steps[i-1])))throw Error('meta');return {...m,prefix}})]);
 if(items[0].status==='fulfilled')radarPhaseMeta=items[0].value;
 let next=items.slice(1).filter(x=>x.status==='fulfilled').map(x=>x.value);if(next.length)radarRegionalMeta=next;
 }finally{radarPhaseMetaPending=null;radarQueuePaint()}})().catch(()=>{});
}
function radarPhaseCovers(m,b){let [la,lo,s,rows,cols]=m.grid;return b[0]>=lo-.01&&b[1]<=lo+s*(cols-1)+.01&&b[2]>=la-.01&&b[3]<=la+s*(rows-1)+.01}
function radarPhaseOptions(regional,world,seconds,bounds){return [...regional.filter(m=>radarPhaseCovers(m,bounds)),...(world?[world]:[])].map(m=>({m,interval:radarPhaseInterval(m,seconds)})).filter(x=>x.interval).sort((a,b)=>b.m.run.localeCompare(a.m.run)||a.m.grid[2]-b.m.grid[2])}
function radarModelClass(s,r){if(!Number.isFinite(s)||!Number.isFinite(r)||s<0||r<0)return 0;if(s>=.05&&r>=.1)return 8;if(s>=.05)return s>=5?7:s>=2?6:s>=.5?5:4;if(r>=.1)return r>=5?3:r>=1?2:1;return 0}
function radarSixHourTimeline(last,now){let start=Math.floor(now/60000)*60,valid=last&&Number.isFinite(last.time)&&now-last.time*1000<=30*60000&&last.time*1000<=now+60000;return Array.from({length:37},(_,i)=>{let time=start+i*600,lead=valid?(time-last.time)/60:Infinity;return {time,estimated:true,modelOnly:!valid||i>12||lead>120,leadMinutes:i*10}})}
function radarModelTimeline(now){return radarSixHourTimeline(null,now)}
function radarPaintForecast(P,w,h,f,phase){
 radarShowingModel=true;let data=phase||radarPhaseFrame(f);
 if(!data||!data.validCells){radarStatus+=' · ECMWF tahmini: '+radarPhaseStatus;return false}
 let key=[data.key,...view,w,h].join('|');
 if(radarModelCache?.key!==key){let c=document.createElement('canvas');c.width=Math.min(540,Math.max(1,w));c.height=Math.max(1,Math.round(c.width*h/w));let x=c.getContext('2d'),im=x.createImageData(c.width,c.height),source={grid:data.grid,a:data.forecast};let wet=0;for(let y=0;y<c.height;y++)for(let j=0;j<c.width;j++){let k=(y*c.width+j)*4;radarPhaseSmooth(source,P.lat((y+.5)*h/c.height),P.lon((j+.5)*w/c.width),im.data,k);if(im.data[k+3]>0)wet++}x.putImageData(im,0,0);radarModelCache={key,c,wet}}
 ctx.drawImage(radarModelCache.c,0,0,w,h);radarStatus+=' · ECMWF TAHMİNİ (radar değil)'+(radarModelCache.wet?'':' · Modelde bu alanda yağış yok')+' · '+radarPhaseStatus;return true
}
function radarPhaseMake(frame,end,key){
 let ti=frame.steps.indexOf(end);if(ti<0)throw Error('phase time');
 let s=frame.fields.snowfall,r=frame.fields.rain,t=frame.fields.temperature_2m,t8=frame.fields.temperature_850hPa;
 let read=(f,j)=>!f||f.a[j]===-32768?NaN:f.a[j]/f.scale,a=new Uint8Array(frame.size),forecast=new Uint8Array(frame.size),offset=ti*frame.size,validCells=0;
 for(let j=0;j<a.length;j++){let sv=read(s,offset+j),rv=read(r,offset+j);a[j]=radarPhaseClass(sv,rv,read(t,offset+j),read(t8,offset+j));if(Number.isFinite(sv)&&Number.isFinite(rv)&&sv>=0&&rv>=0){validCells++;forecast[j]=radarModelClass(sv,rv)}}
 return {key,grid:frame.grid,a,forecast,validCells}
}
function radarPhaseRemember(key,frame){radarPhaseFrames.set(key,frame);while(radarPhaseFrames.size>4)radarPhaseFrames.delete(radarPhaseFrames.keys().next().value)}
function radarPhaseFrame(f){
 radarPhaseRequestMeta();let options=radarPhaseOptions(radarRegionalMeta,radarPhaseMeta,f.time,view);
 if(!options.length){radarPhaseStatus=radarPhaseMetaPending?'ECMWF verisi yükleniyor':'ECMWF zamanı uyumsuz · orijinal radar';return null}
 let pending=false;
 for(let {m,interval:{end,start,key:baseKey}} of options){
 let key=baseKey+'|'+(m.prefix||'world')+'|'+m.at,hit=radarPhaseFrames.get(key);
 let title='ECMWF IFS · '+String(m.grid[2]).replace('.',',')+'° · '+m.run.replace('T',' ')+'Z · +'+start+'–'+end+' sa';
 if(hit){radarPhaseStatus=title+(pending?' · yeni kaynak bekleniyor':'');return hit}
 if(m.prefix){
  let rk=m.prefix+'|'+m.run+'|'+m.at;
  let frame=raw?.model==='ecmwf_ifs025'&&!raw.world&&raw.run===m.run&&raw.grid.join(',')===m.grid.join(',')&&raw.steps.includes(end)?raw:radarRegionalData?.key===rk?radarRegionalData.frame:null;
  if(frame){try{let ph=radarPhaseMake(frame,end,key);radarPhaseRemember(key,ph);radarPhaseStatus=title;return ph}catch(e){radarPhaseFailures.set(rk,Date.now())}}
  if(!radarRegionalPending&&Date.now()-(radarPhaseFailures.get(rk)||0)>120000){
   radarRegionalPending=(async()=>{try{let name=m.prefix+'-'+worldKey(m.run)+'.json',rr=await getRegional(name,'ecmwf_ifs025',{run:m.run,steps:[end],at:m.at});if(rr.run!==m.run||rr.grid.join(',')!==m.grid.join(',')||!rr.steps.includes(end))throw Error('region mismatch');radarRegionalData={key:rk,frame:rr};radarPhaseFailures.delete(rk)}catch(e){radarPhaseFailures.set(rk,Date.now())}finally{radarRegionalPending=null;radarQueuePaint()}})();
  }pending=pending||!!radarRegionalPending;continue;
 }
 if(!radarPhasePending.has(key)&&Date.now()-(radarPhaseFailures.get(key)||0)>120000){
  let work=(async()=>{try{let name='ecmwf-'+worldKey(m.run)+'-'+String(end).padStart(3,'0')+'.json',frame=await decodeRaw(await json(worldRoot+name+'?v='+m.at),'ecmwf_ifs025');if(frame.run!==m.run||frame.steps.length!==1||frame.steps[0]!==end||frame.grid.join(',')!==m.grid.join(','))throw Error('world mismatch');radarPhaseRemember(key,radarPhaseMake(frame,end,key));radarPhaseFailures.delete(key)}catch(e){radarPhaseFailures.set(key,Date.now())}finally{radarPhasePending.delete(key);radarQueuePaint()}})();radarPhasePending.set(key,work);
 }pending=pending||radarPhasePending.has(key)
 }radarPhaseStatus=pending?'Güncel ECMWF tür verisi yükleniyor':'ECMWF tür verisi alınamadı · orijinal radar';return null
}
function radarPhaseSmooth(frame,lat,lon,out,k){
 let [la,lo,step,rows,cols]=frame.grid,x=(lon-lo)/step,y=(lat-la)/step;
 if(x<0||y<0||x>cols-1||y>rows-1)return;
 let ix=Math.min(cols-2,Math.floor(x)),iy=Math.min(rows-2,Math.floor(y)),u=x-ix,v=y-iy;
 // Smooth spatial weights, not fabricated precipitation or blended phase classes.
 u=u*u*(3-2*u);v=v*v*(3-2*v);
 let p=iy*cols+ix,a=frame.a,ids=[a[p],a[p+1],a[p+cols],a[p+cols+1]],ws=[(1-u)*(1-v),u*(1-v),(1-u)*v,u*v];
 let totals=[0,0,0,0],rs=[0,0,0,0],gs=[0,0,0,0],bs=[0,0,0,0];
 for(let j=0;j<4;j++){let id=ids[j],family=id===8?3:id>=4?2:id>=1?1:0,weight=ws[j],co=radarPhaseColors[id];if(!co)continue;totals[family]+=weight;rs[family]+=weight*co[0];gs[family]+=weight*co[1];bs[family]+=weight*co[2]}
 let family=1;for(let j=2;j<4;j++)if(totals[j]>totals[family])family=j;
 let weight=totals[family];if(weight<=.5)return;
 let confidence=Math.min(1,(weight-.5)/.4);confidence=confidence*confidence*(3-2*confidence);
 out[k]=rs[family]/weight;out[k+1]=gs[family]/weight;out[k+2]=bs[family]/weight;out[k+3]=Math.round(confidence*235);
}
function radarPhaseRecolor(pixels,mask){
 let echoes=0,typed=0;
 for(let k=0;k<pixels.length;k+=4){if(pixels[k+3]<8)continue;echoes++;let mix=mask[k+3]/255;if(mix<.02)continue;
 // Retain the source radar texture and transparency; never add a new echo.
 let light=(.2126*pixels[k]+.7152*pixels[k+1]+.0722*pixels[k+2])/255,shade=.76+.32*light;
 for(let j=0;j<3;j++)pixels[k+j]=Math.round(pixels[k+j]*(1-mix)+Math.min(255,mask[k+j]*shade)*mix);
 typed++;
 }return {echoes,typed}
}
function radarDrawPhase(source,P,w,h,frame){
 if(!frame){ctx.drawImage(source,0,0,w,h);return}
 try{
  let rw=Math.min(600,source.width),rh=Math.max(1,Math.round(rw*source.height/source.width));
  let c=radarPhaseCanvas||(radarPhaseCanvas=document.createElement('canvas'));if(c.width!==rw||c.height!==rh){c.width=rw;c.height=rh}
  let x=c.getContext('2d',{willReadFrequently:true});x.clearRect(0,0,rw,rh);x.drawImage(source,0,0,rw,rh);
  let key=[frame.key,...view,w,h,rw,rh].join('|');
  if(radarPhaseMask?.key!==key){let a=new Uint8ClampedArray(rw*rh*4),lons=Float64Array.from({length:rw},(_,j)=>P.lon((j+.5)*w/rw));for(let y=0;y<rh;y++){let lat=P.lat((y+.5)*h/rh);for(let j=0;j<rw;j++)radarPhaseSmooth(frame,lat,lons[j],a,(y*rw+j)*4)}radarPhaseMask={key,a}}
  let image=x.getImageData(0,0,rw,rh),counts=radarPhaseRecolor(image.data,radarPhaseMask.a);
  x.putImageData(image,0,0);ctx.drawImage(c,0,0,w,h);
  radarPhaseStatus+=' · '+(counts.echoes?'Tür eşleşmesi %'+Math.round(counts.typed/counts.echoes*100):'Radar yankısı yok');
 }catch(e){ctx.drawImage(source,0,0,w,h);radarPhaseStatus='Tür katmanı işlenemedi · orijinal radar'}
}
function radarPhaseLegend(){
 const n=el('legend');n.innerHTML='<div style="display:block!important;flex:1 1 100%;width:100%;min-width:0;box-sizing:border-box"><div style="display:flex;align-items:center;justify-content:space-between;gap:6px"><span style="font-weight:700">Radar + ECMWF (tahmini)</span><button id="radarPhaseToggle" type="button" style="font-size:11px;white-space:nowrap;color:#eaf5ff;background:#10365d;border:1px solid #358aca;border-radius:6px;padding:3px 7px">'+(radarPhaseEnabled?'Tür: Açık':'Tür: Kapalı')+'</button></div><div style="display:flex;flex-wrap:wrap;gap:4px 8px;font-size:10px">'+[['Yağmur',1],['Hafif kar',4],['Orta kar',5],['Yoğun kar',6],['Çok yoğun kar',7],['Kar+yağmur',8]].map(([s,k])=>'<span><i style="display:inline-block;width:12px;height:10px;background:rgb('+radarPhaseColors[k].join(',')+');margin-right:3px"></i>'+s+'</span>').join('')+'</div><div id="radarPhaseNote" style="padding:4px 0;font-size:10px;color:#bde7ff"></div><div style="font-size:10px"><a href="https://www.rainviewer.com/" target="_blank" rel="noopener" style="color:#bde7ff">RainViewer</a> + ECMWF tür tahmini. +6 sa: Son gözlemden en fazla 120 dk radar hareketi; sonrası ECMWF yağış tahmini. Ara kareler görseldir. Kaynak değişimi açıkça gösterilir.</div><div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:5px"><button id="radarObserved" type="button">Son gözlem</button><button id="radarForward" type="button">+6 sa tahmin</button><button id="radarModelRain" type="button">ECMWF +6 sa</button><button id="radarCloudToggle" type="button">Bulut: Kapalı</button><a href="https://mgm.gov.tr/sondurum/radar.aspx?rG=anm&amp;rR=00&amp;rU=max" target="_blank" rel="noopener" style="color:#bde7ff;padding:5px">MGM resmi radar ↗</a></div></div>';
 el('radarPhaseToggle').onclick=()=>{radarPhaseEnabled=!radarPhaseEnabled;radarPhaseLegend();draw()};el('radarObserved').onclick=()=>{radarMode='past';loadRadar()};el('radarForward').onclick=()=>{radarMode='future';loadRadar()};el('radarModelRain').onclick=()=>{radarMode='model';loadRadar()};el('radarCloudToggle').textContent='Bulut: '+(radarCloudEnabled?'Açık':'Kapalı');el('radarCloudToggle').onclick=()=>{radarCloudEnabled=!radarCloudEnabled;el('radarCloudToggle').textContent='Bulut: '+(radarCloudEnabled?'Açık':'Kapalı');draw()};
}

atlasRadarPaint=function(P,w,h){let f=frames[idx];radarFrameReady=false;radarPhaseStatus=radarPhaseEnabled?'ECMWF tür verisi bekleniyor':'Orijinal radar renkleri';if(!f)return;if(f.modelOnly){radarStatus='ECMWF yağış tahmini';radarShowingModel=true;radarFrameReady=radarPaintForecast(P,w,h,f,null);radarUI();let n=el('radarPhaseNote');if(n)n.textContent=radarPhaseStatus;return}if(!host)return;let phase=radarPhaseEnabled?radarPhaseFrame(f):null;radarShowingModel=false;let plan=radarTilePlan([P.lon(0),P.lat(h),P.lon(w),P.lat(0)],w),ready=0,errors=0,coverage=0;if(!plan.list.length){radarStatus='Radar kapsama alanı dışında';radarUI();return}ctx.save();let clouds=radarCloudEnabled&&radarCloud(P,w,h,f);for(let t of plan.list){let e=radarTile(radarURL('/v2/coverage/0',t,true));if(e.state==='ready'){ctx.globalAlpha=.20;radarDrawTile(e.img,t,P,w,h);coverage++}}ctx.globalAlpha=1;if(f.estimated){let m=radarBuildMotion(P,w,h,plan);if(m.error||coverage!==plan.list.length||m.empty){let last=radarHistory.at(-1);if(last){let fallback=radarRaster(last,plan,P,w,h);radarDrawPhase(fallback.c,P,w,h,null);radarStatus=(m.error|| (m.empty?'Belirgin yankı doğrulanamadı':'Kapsam bilgisi eksik'))+' · Son gözlem '+stamp(last.time*1000)+' gösteriliyor; ileri tahmin yok';radarFrameReady=fallback.ready===plan.list.length;if(m.empty||m.error||coverage!==plan.list.length){let available=radarPhaseFrame(f);if(available?.validCells){ctx.clearRect(0,0,w,h);radarFrameReady=radarPaintForecast(P,w,h,f,available)}else{radarFrameReady=false;radarStatus+=' · '+radarPhaseStatus}}}else radarStatus='İleri tahmin için radar gözlemi yok'}else{let lead=Math.max(0,(f.time-m.last.time)/60);radarDrawPhase(radarAdvect(m,lead),P,w,h,phase);radarFrameReady=true;radarStatus=(m.empty?'Son gözlemde belirgin yankı yok':m.moving?'Bölgesel hareket · '+m.moving+'/'+m.nodes+' bölge · '+Math.round(lead)+' dk':'Ölçülen radar hareketi çok düşük')+(lead>60?' · belirsizlik yüksek':'')}}else{let raster=radarRaster(f,plan,P,w,h);ready=raster.ready;errors=raster.errors;radarDrawPhase(raster.c,P,w,h,phase);radarFrameReady=ready===plan.list.length;radarStatus=ready?('Radar '+ready+'/'+plan.list.length+' parça'+(errors?' · eksik alan var':'')):errors===plan.list.length&&errors?'Radar görüntüsü alınamadı':'Radar görüntüsü yükleniyor';if(radarFrameReady||errors===plan.list.length){let echo=radarSourceHasEcho(raster.c);if(echo===false){radarStatus=errors?'Radar görüntüsü alınamadı':'Gözlemde görünür yankı yok';radarFrameReady=radarPaintForecast(P,w,h,f,phase)}else if(echo===null)radarStatus+=' · yankı okunamadı'}}ctx.restore();if(radarTileIssue)radarStatus+=' · '+radarTileIssue;radarStatus+=(clouds?' · Bulut: model':'');let phaseNote=el('radarPhaseNote');if(phaseNote)phaseNote.textContent=radarPhaseStatus;radarUI()};

/* Interpolate only the weather overlay. Keep geography fixed and never label visual frames as observations. */
const radarPaintDiscrete=atlasRadarPaint;
let radarVisual=null,radarTween=null,radarAnimRAF=0,radarLastPaint=0,radarCapture=null;
function radarVisualReset(){cancelAnimationFrame(radarAnimRAF);radarAnimRAF=0;radarVisual=null;radarTween=null;radarCapture=null;radarLastPaint=0}
function radarCanTween(a,b,active){return !!(active&&a&&b&&a.key===b.key&&a.source===b.source&&b.time>a.time&&b.time-a.time<=1800)}
function radarVisualTick(){
 if(radarAnimRAF||!playing||!atlasRadarMode||!radarTween)return;
 radarAnimRAF=requestAnimationFrame(now=>{radarAnimRAF=0;if(!playing||!atlasRadarMode||!radarTween)return;if(now-radarLastPaint>=40||now>=radarTween.start+radarTween.duration){radarLastPaint=now;draw()}radarVisualTick()})
}
function radarVisualLabel(f,txt){let n=el('timeText');if(n)n.textContent=txt+' · '+stamp(f.time*1000)+' TSİ';let v=el('validTime');if(v)v.textContent=(f.source==='model'?'ECMWF tahmini':f.source==='motion'?'Radar hareket tahmini':'Radar gözlemi')+' · '+stamp(f.time*1000)+' TSİ'}
atlasRadarPaint=function(P,w,h){
 let f=frames[idx],key=[...view,w,h,radarMode,radarPhaseEnabled,radarCloudEnabled].join('|'),main=ctx;
 if(!f){radarVisualReset();return radarPaintDiscrete(P,w,h)}
 if(radarVisual&&radarVisual.key!==key)radarVisualReset();
 if(radarTween){
  let t=radarTween;if(t.next.key!==key||t.next.time!==f.time){radarTween=null}
  else if(playing){
   let p=Math.max(0,Math.min(1,(performance.now()-t.start)/t.duration));
   if(p>=1){radarVisual=t.next;radarTween=null;radarFrameReady=true;main.drawImage(t.next.c,0,0,w,h);radarUI();return}
   try{if(t.flow)atlasWarpWeather(t.mix,t.flow,p);else atlasBlendFrames(t.mix,t.old.c,t.next.c,p,0,0);main.drawImage(t.mix,0,0,w,h)}catch(e){main.drawImage(t.old.c,0,0,w,h)}
   radarFrameReady=false;
   radarVisualLabel({source:t.next.source,time:Math.round(t.old.time+(t.next.time-t.old.time)*p)},'Görsel ara geçiş');
   radarVisualTick();return;
  }else radarTween=null;
 }
 let cap=radarCapture||(radarCapture=document.createElement('canvas'));if(cap.width!==w||cap.height!==h){cap.width=w;cap.height=h}
 let cc=cap.getContext('2d',{willReadFrequently:true});cc.clearRect(0,0,w,h);
 try{ctx=cc;radarPaintDiscrete(P,w,h)}finally{ctx=main}
 let source=radarShowingModel?'model':f.estimated?'motion':'obs';
 if(!radarFrameReady){
  if(playing&&radarVisual){main.drawImage(radarVisual.c,0,0,w,h);radarVisualLabel(radarVisual,'Yeni kare yükleniyor · Son görüntü')}
  else main.drawImage(cap,0,0,w,h);
  return;
 }
 let prev=radarVisual;
 if(prev&&prev.key===key&&prev.time===f.time&&prev.source===source){main.drawImage(cap,0,0,w,h);prev.c=atlasCopyCanvas(cap);return}
 let next={key,time:f.time,source,c:atlasCopyCanvas(cap)};
 if(radarCanTween(prev,next,playing)){
  let mix=document.createElement('canvas');mix.width=Math.min(300,w);mix.height=Math.max(1,Math.round(mix.width*h/w));let flow=null;
  try{flow=atlasPrepareFlow(prev.c,next.c,mix.width,mix.height)}catch(e){}
  radarTween={old:prev,next,mix,flow,start:performance.now(),duration:Math.max(450,Math.min(1800,+el('speed').value||900))};
  main.drawImage(prev.c,0,0,w,h);radarFrameReady=false;radarVisualLabel(prev,'Görsel ara geçiş');radarVisualTick();return;
 }
 radarVisual=next;main.drawImage(next.c,0,0,w,h)
};

function radarUI(){if(!atlasRadarMode)return;let f=frames[idx],time=f?stamp(f.time*1000)+' TSİ':'—',obs=radarHistory.at(-1);el('validTime').textContent=(radarShowingModel?'ECMWF TAHMİNİ · ':f?.estimated?'Hareket tahmini · ':'Radar gözlemi · ')+time;el('timeText').textContent=time+' · '+(f?(f.estimated?('+'+(Number.isFinite(f.leadMinutes)?f.leadMinutes:idx*10)+' dk · '):'Gözlem ')+(idx+1)+'/'+frames.length:'veri yok');el('mapinfo').textContent=(radarShowingModel?'ECMWF model · ':'RainViewer · ')+radarStatus+(obs?' · Son gözlem '+stamp(obs.time*1000):'');el('hour').max=Math.max(0,frames.length-1);el('hour').value=idx;el('hour').disabled=frames.length<2;el('play').textContent=playing?'Ⅱ':'▶';for(let key of ['first','prev','play','next','last'])el(key).disabled=frames.length<2;el('atlasLiveButton').textContent=radarMode==='model'?'◉ ECMWF tahmin':radarMode==='future'?'◉ Radar/ECMWF · +6 sa':'◉ Radar · Geçmiş';el('atlasSlotsCount').textContent='Model saatleri';}
function radarStop(){playing=false;clearTimeout(radarTimer);radarTimer=null;let had=!!radarTween;radarVisualReset();if(atlasRadarMode){radarUI();if(had)draw()}}
function radarShow(n){if(!frames.length)return;idx=Math.max(0,Math.min(frames.length-1,n));radarStatus='Radar görüntüsü yükleniyor';radarUI();draw()}
function radarPlay(){if(playing){radarStop();return}if(frames.length<2)return;playing=true;radarUI();function tick(){if(!atlasRadarMode||!playing)return;if(radarFrameReady&&!radarTween)radarShow((idx+1)%frames.length);radarTimer=setTimeout(tick,radarFrameReady?Math.max(450,+el('speed').value||1000):100)}tick()}
async function loadRadar(){radarStop();let token=++serial;radarShowingModel=false;if(radarMode==='model'){frames=radarModelTimeline(Date.now());radarShow(0);return}radarStatus='Radar zamanları sorgulanıyor';radarUI();try{let ctrl=new AbortController(),to=setTimeout(()=>ctrl.abort(),12000),j;try{let res=await fetch('https://api.rainviewer.com/public/weather-maps.json',{cache:'no-store',signal:ctrl.signal});if(!res.ok)throw Error('HTTP '+res.status);j=await res.json()}finally{clearTimeout(to)}if(!atlasRadarMode||token!==serial)return;let list=atlasRadarFrames(j,Date.now());if(!list.length)throw Error('Radar kaydı yok');if(Date.now()-list.at(-1).time*1000>30*60000)throw Error('Radar kaynak zamanı 30 dakikadan eski');host=j.host;radarHistory=list;radarMotionCache=null;radarCloudCache=null;frames=radarMode==='future'?radarSixHourTimeline(list.at(-1),Date.now()):list;if(!frames.length){radarMode='past';frames=list;radarShow(frames.length-1);radarStatus='Son gözlem eski; ileri tahmin kullanılamıyor';radarUI()}else radarShow(radarMode==='future'?0:frames.length-1)}catch(e){if(!atlasRadarMode||token!==serial)return;radarMode='model';frames=radarModelTimeline(Date.now());radarStatus='Radar alınamadı: '+e.message+' · ECMWF tahmini seçildi';radarShow(0)}}
const normalControls={};for(let id of ['first','prev','play','next','last','hour','refresh','latest']){let event=id==='hour'?'oninput':'onclick';normalControls[id]={event,fn:el(id)[event]};el(id)[event]=function(e){if(!atlasRadarMode)return normalControls[id].fn?.call(this,e);if(id==='first'){radarStop();radarShow(0)}else if(id==='last'){radarStop();radarShow(frames.length-1)}else if(id==='prev'){radarStop();radarShow(idx-1)}else if(id==='next'){radarStop();radarShow(idx+1)}else if(id==='hour'){radarStop();radarShow(+el('hour').value)}else if(id==='play')radarPlay();else loadRadar()}}
function openRadar(mode='past'){if(atlasRadarMode){if(radarMode===mode){closeRadar();return}radarMode=mode;loadRadar();return}radarMode=mode;stop();oldInfo=el('mapinfo').textContent;oldLegendHeight=el('legend').offsetHeight;oldBadge=el('atlasLiveButton').textContent;atlasRadarMode=true;document.body.classList.add('atlasRadarActive');el('legend').style.minHeight=oldLegendHeight+'px';frames=[];radarHistory=[];radarMotionCache=null;radarCloudCache=null;idx=0;radarStatus='Radar yükleniyor';legend();sync();radarUI();draw();loadRadar();clearInterval(refreshTimer);refreshTimer=setInterval(()=>{if(atlasRadarMode&&!playing)loadRadar()},300000)}
function closeRadar(){if(!atlasRadarMode)return;radarStop();atlasRadarMode=false;radarPumpTiles();++serial;clearInterval(refreshTimer);document.body.classList.remove('atlasRadarActive');el('legend').style.minHeight='';el('atlasLiveButton').textContent=oldBadge;el('mapinfo').textContent=oldInfo;el('hour').disabled=false;el('hour').max=Math.max(0,times.length-1);for(let key of ['first','prev','play','next','last'])el(key).disabled=false;slots();render();fitPlayer()}
el('quickRadar').onclick=()=>openRadar('past');
el('atlasLiveButton').addEventListener('click',()=>{if(atlasRadarMode)closeRadar()},true);
for(let id of ['model','layer'])el(id).addEventListener('change',()=>{if(atlasRadarMode)closeRadar()},true);
for(let b of document.querySelectorAll('[data-run]'))b.addEventListener('click',()=>{if(atlasRadarMode)closeRadar()},true);
el('slots').addEventListener('click',e=>{if(atlasRadarMode){e.stopImmediatePropagation();e.preventDefault()}},true);

/* ULL: closed Z500 lows, not confirmed cold-core cutoffs. */
function atlasULLFind(input,g){
 const [lat0,lon0,step,rows,cols]=g;
 if(!input||input.length!==rows*cols||rows<5||cols<5||!(step>0))return {valid:false,centers:[]};
 const stride=Math.max(1,Math.ceil(.5/step)),s=step*stride,ny=Math.floor((rows-1)/stride)+1,nx=Math.floor((cols-1)/stride)+1,a=new Float32Array(nx*ny);
 let good=0;
 for(let y=0;y<ny;y++)for(let x=0;x<nx;x++){let z=input[y*stride*cols+x*stride];a[y*nx+x]=z>=3500&&z<=6500?z:NaN;if(Number.isFinite(a[y*nx+x]))good++}
 if(good<.8*a.length)return {valid:false,centers:[]};
 const candidates=[],dirs=[[-1,-1],[0,-1],[1,-1],[-1,0],[1,0],[-1,1],[0,1],[1,1]];
 for(let y=1;y<ny-1;y++){let lat=lat0+y*s;if(Math.abs(lat)<20||Math.abs(lat)>75)continue;for(let x=1;x<nx-1;x++){let z=a[y*nx+x];if(!Number.isFinite(z))continue;let ns=dirs.map(([dx,dy])=>a[(y+dy)*nx+x+dx]);if(ns.every(v=>Number.isFinite(v)&&v>=z)&&ns.some(v=>v>z))candidates.push({x,y,z,lat,lon:lon0+x*s})}}
 candidates.sort((a,b)=>a.z-b.z);let result=[],covered=new Uint8Array(a.length);
 for(const p of candidates.slice(0,120)){
  let k=p.y*nx+p.x;if(covered[k])continue;
  let q=[k],seen=new Set(q),edges=[],closed=true,cos=Math.max(.25,Math.cos(p.lat*Math.PI/180)),level=p.z+30;
  for(let n=0;n<q.length&&closed;n++){let j=q[n],x=j%nx,y=Math.floor(j/nx);if(x===0||x===nx-1||y===0||y===ny-1||Math.hypot((x-p.x)*s*cos,(y-p.y)*s)*111>1500||q.length>12000){closed=false;break}
   for(let [dx,dy] of dirs){let h=(y+dy)*nx+x+dx,v=a[h];if(!Number.isFinite(v)){closed=false;break}if(v<level&&!seen.has(h)){seen.add(h);q.push(h)}}
   if(!closed)break;
   for(let [dx,dy] of [[-1,0],[1,0],[0,-1],[0,1]]){let h=(y+dy)*nx+x+dx;if(a[h]>=level){let lon=lon0+x*s,lat=lat0+y*s;edges.push(dx?[[lon+dx*s/2,lat-s/2],[lon+dx*s/2,lat+s/2]]:[[lon-s/2,lat+dy*s/2],[lon+s/2,lat+dy*s/2]])}}
  }
  if(!closed||q.length<3||!edges.length)continue;
  for(let j of q)covered[j]=1;
  result.push({lat:p.lat,lon:p.lon,z:p.z,level,edges});if(result.length>=24)break;
 }
 return {valid:true,centers:result}
}
const ullKey='ull_500',ullOption=new Option('ULL · 500 hPa kapalı alçak adayları',ullKey);
cfg[ullKey]={...cfg.geopotential_500hPa,title:'ULL · 500 hPa kapalı alçak adayları'};
el('layer').append(ullOption);
const ullFields=fields,ullDraw=draw,ullLegend=legend,ullAvailability=updateLayerAvailability;
const ullAllowed=()=>['gfs_seamless','ecmwf_ifs025'].includes(model);
fields=function(t,k){return ullFields(t,k===ullKey?'geopotential_500hPa':k)};
updateLayerAvailability=function(){ullAvailability();ullOption.disabled=!ullAllowed();if(layer===ullKey&&!ullAllowed()){layer='temperature_2m';el('layer').value=layer;legend();draw()}};
legend=function(){ullLegend();if(layer===ullKey){let n=document.createElement('div');n.id='atlasULLInfo';n.style.cssText='font-size:11px;padding:5px;color:#d9eaff';n.textContent='Pembe sınır: merkezin 30 m üzerindeki kapalı yükseklik alanı · ULL adayı. Soğuk çekirdek ve ana akımdan kopuş doğrulanmaz.';el('legend').append(n)}};
let ullRaw=null,ullRun=null,ullCache=new Map();
function ullAt(t){if(ullRaw!==raw||ullRun!==activeRun){ullRaw=raw;ullRun=activeRun;ullCache.clear()}let key=[model,t,...grid].join('|');if(ullCache.has(key))return ullCache.get(key);let h=ullFields(t,'geopotential_500hPa'),result=atlasULLFind(h,grid);if(result.valid){if(ullCache.size>=8)ullCache.delete(ullCache.keys().next().value);ullCache.set(key,result)}return result}
function ullDist(a,b){let lat=(a.lat+b.lat)/2*Math.PI/180,dl=((b.lon-a.lon+540)%360)-180;return Math.hypot(b.lat-a.lat,dl*Math.cos(lat))*111.2}
draw=function(){ullDraw();if(![ullKey,'ull_precip'].includes(layer)||!gridReady||!times[i]||atlasRadarMode||satMode==='observed')return;
 if(layer==='ull_precip'){let note=el('atlasULLRainInfo'),a=ullRainData(times[i]);if(note)note.textContent=a.some(Number.isFinite)?'Renksiz: eşik altı · Gri tarama: veri yok · Yağış, seçili modelin kendi tahminidir; ULL kaynaklı olduğu doğrulanmaz.':'Bu model/saat için kar ve yağmur verisi eksik.';ullRainPointUpdate()}
 let note=el('atlasULLInfo'),current=ullAt(times[i]);if(!current.valid){if(note)note.textContent='Bu koşum/saat için yeterli gerçek 500 hPa yükseklik verisi yok.';return}
 let earlier=null,dt=0;if(i>0){dt=(Date.parse(times[i]+'Z')-Date.parse(times[i-1]+'Z'))/3600000;if(dt>0&&dt<=12&&(!raw?.world||raw.frames.has(times[i-1])))earlier=ullAt(times[i-1])}
 let r=canvas.getBoundingClientRect(),w=Math.round(r.width),h=Math.round(r.height),P=projection(w,h),dpr=Math.min(devicePixelRatio||1,2.75),visible=0;
 ctx.save();ctx.setTransform(dpr,0,0,dpr,0,0);ctx.lineJoin='round';ctx.lineCap='round';
 for(let a of current.centers){ctx.beginPath();for(let [u,v] of a.edges){ctx.moveTo(P.x(u[0]),P.y(u[1]));ctx.lineTo(P.x(v[0]),P.y(v[1]))}ctx.strokeStyle='#35102c';ctx.lineWidth=3;ctx.stroke();ctx.strokeStyle='#ff39bd';ctx.lineWidth=1.8;ctx.stroke();
 let x=P.x(a.lon),y=P.y(a.lat);if(x<0||x>w||y<0||y>h)continue;visible++;
 let previous=earlier?.valid?earlier.centers.map(b=>[ullDist(a,b),b]).filter(([d])=>d<=Math.min(500,dt*100)).sort((a,b)=>a[0]-b[0]):null;
 if(previous?.length&&(!previous[1]||previous[1][0]>previous[0][0]*1.5)){let [dist,b]=previous[0],bx=P.x(b.lon),by=P.y(b.lat);if(dist>10&&Math.hypot(x-bx,y-by)>5){let ang=Math.atan2(y-by,x-bx);ctx.strokeStyle='#fff4a1';ctx.lineWidth=2;ctx.setLineDash([4,3]);ctx.beginPath();ctx.moveTo(bx,by);ctx.lineTo(x,y);ctx.stroke();ctx.setLineDash([]);ctx.beginPath();ctx.moveTo(x-10*Math.cos(ang-.5),y-10*Math.sin(ang-.5));ctx.lineTo(x,y);ctx.lineTo(x-10*Math.cos(ang+.5),y-10*Math.sin(ang+.5));ctx.stroke()}}
 ctx.fillStyle='#99275e';ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.beginPath();ctx.arc(x,y,10,0,Math.PI*2);ctx.fill();ctx.stroke();ctx.fillStyle='#fff';ctx.font='bold 13px system-ui';ctx.textAlign='center';ctx.fillText('A',x,y+4);ctx.font='bold 11px system-ui';ctx.lineWidth=3;ctx.strokeStyle='#172342';let lx=Math.max(42,Math.min(w-42,x));ctx.strokeText('ULL? '+Math.round(a.z)+' m',lx,Math.max(12,y-14));ctx.fillText('ULL? '+Math.round(a.z)+' m',lx,Math.max(12,y-14));
 }ctx.restore();
 if(note)note.textContent=(visible?visible+' kapalı alçak adayı görünür.':'Bu görünümde kapalı alçak adayı saptanmadı.')+' · Pembe: +30 m sınırı. Sarı kesik ok: önceki model karesinden olası yer değiştirme. Soğuk çekirdek/kopuş doğrulanmaz; veri sınırındaki sistemler kaçabilir.';
};


/* Combined ULL + actual selected-model precipitation. Categorical cells,
   never derived from the upper low itself; no cross-model substitution. */
const ullRainKey='ull_precip',ullRainOption=new Option('ULL · Yağış analizi (kar / yağmur)',ullRainKey);
const ullRainColors=['#cbd5e1','#52d96a','#13a844','#075e31','#d3b5ff','#8844e9','#df16d3','#ff333e','#ffad22'];
function ullRainClass(s,r){
 if(!Number.isFinite(s)||!Number.isFinite(r)||s<0||r<0)return NaN;
 if(s>=.05&&r>=.1)return 8;
 if(s>=.05)return s>=5?7:s>=2?6:s>=.5?5:4;
 if(r>=.1)return r>=5?3:r>=1?2:1;
 return 0;
}
cfg[ullRainKey]={title:'ULL · Yağış analizi',unit:'model yağışı',stops:[0,1,2,3,4,5,6,7,8],colors:ullRainColors};
el('layer').append(ullRainOption);
let ullRainCache=null,ullRainRaw=null,ullRainRun=null,ullRainTime=null,ullRainGrid='';
const ullRainFields=fields,ullRainColor=color,ullRainInterp=interp,ullRainAvailability=updateLayerAvailability,ullRainLegend=legend,ullRainPoint=renderPoint;
function ullRainData(t){
 let key=grid.join(',');
 if(ullRainCache&&ullRainRaw===raw&&ullRainRun===activeRun&&ullRainTime===t&&ullRainGrid===key)return ullRainCache;
 let a=new Float32Array(grid[3]*grid[4]);a.fill(NaN);
 if(raw&&raw.model===model&&ullAllowed()&&(!raw.world||raw.frames.has(t))){let s=ullRainFields(t,'snowfall'),r=ullRainFields(t,'rain');for(let j=0;j<a.length;j++)a[j]=ullRainClass(s[j],r[j]);}
 ullRainRaw=raw;ullRainRun=activeRun;ullRainTime=t;ullRainGrid=key;ullRainCache=a;return a
}
fields=function(t,k){return k===ullRainKey?ullRainData(t):ullRainFields(t,k)};
interp=function(a,lat,lon){return layer===ullRainKey&&a===ullRainCache?cellValue(a,lat,lon):ullRainInterp(a,lat,lon)};
color=function(k,v){if(k===ullRainKey)return Number.isInteger(v)&&v>0?ullRainColors[v]:null;return ullRainColor(k,v)};
updateLayerAvailability=function(){ullRainAvailability();ullRainOption.disabled=!ullAllowed();if(layer===ullRainKey&&!ullAllowed()){layer='temperature_2m';el('layer').value=layer;legend();draw()}};
legend=function(){if(layer!==ullRainKey||atlasRadarMode){ullRainLegend();return}let n=el('legend');n.innerHTML='<b>ULL + seçili model yağış şiddeti</b><div style="display:flex;flex-wrap:wrap;gap:4px 8px;font-size:10px">'+[['Yağmur 0,1–1',1],['1–5',2],['≥5 mm/sa',3],['Kar 0,05–0,5',4],['0,5–2',5],['2–5',6],['≥5 cm/sa',7],['Kar+yağmur',8]].map(([s,k])=>'<span><i style="display:inline-block;width:12px;height:10px;background:'+ullRainColors[k]+';margin-right:3px"></i>'+s+'</span>').join('')+'</div><div id="atlasULLRainInfo" style="font-size:10px;padding:3px;color:#d9eaff">Renksiz: eşik altı · Gri tarama: veri yok.</div><div id="atlasULLInfo" style="font-size:10px;padding:3px;color:#d9eaff"></div><div id="atlasULLPointInfo" style="font-size:11px;padding:3px;color:#bde7ff"></div>'};
function ullPointInterval(ts,steps,values,at){
 if(!Number.isInteger(at)||at<0||at>=ts.length)return null;
 let wet=k=>Number.isFinite(values[k])&&values[k]>0,known=k=>Number.isFinite(values[k]),adj=(a,b)=>steps[b]-steps[a]>0&&steps[b]-steps[a]<=6;
 let start=at;if(!wet(start)){if(!known(start))return null;while(start+1<ts.length&&known(start+1)&&adj(start,start+1)&&!wet(start))start++;if(!wet(start))return null}
 while(start>0&&wet(start-1)&&adj(start-1,start))start--;
 let end=start;while(end+1<ts.length&&wet(end+1)&&adj(end,end+1))end++;
 return {first:start,last:end,openStart:start===0||!known(start-1)||!adj(start-1,start),openEnd:end===ts.length-1||!known(end+1)||!adj(end,end+1)}
}
function ullRainPointUpdate(){let n=el('atlasULLPointInfo');if(!n)return;if(!point||!raw||raw.model!==model||!times[i]){n.textContent='Konum ve seçili model verisi gerekli.';return}
 let p=nearest(point),t=times[i],idx=p?.rawIndex;
 if(!Number.isInteger(idx)){n.textContent='Konum veri alanı dışında.';return}
 let s=rawValue(idx,t,'snowfall'),r=rawValue(idx,t,'rain'),code=ullRainClass(s,r),names=['Eşik altı yağış','Hafif yağmur','Orta yağmur','Kuvvetli yağmur','Hafif kar','Orta kar','Yoğun kar','Çok yoğun kar','Kar ve yağmur birlikte'];
 let temp=rawValue(idx,t,'temperature_2m'),t850=rawValue(idx,t,'temperature_850hPa'),depth=rawValue(idx,t,'snow_depth');
 let total=raw.world?null:rawValue(idx,t,'accum');
 let out=point.name+' · '+(names[code]||'Yağış verisi eksik')+' · Kar '+fmt(s,2)+' cm/sa · Yağmur '+fmt(r,2)+' mm/sa · 2 m '+fmt(temp,1)+'°C · 850 hPa '+fmt(t850,1)+'°C · Örtü '+fmt(depth,1)+' cm';
 if(Number.isFinite(total))out+=' · Koşumdan toplam kar '+fmt(total,1)+' cm';
 if(!raw.world){let vs=times.map(x=>ullRainClass(rawValue(idx,x,'snowfall'),rawValue(idx,x,'rain'))),st=times.map((x,j)=>lead(x,j)),win=ullPointInterval(times,st,vs,i);if(win){out+=' · '+(win.openStart?'Başlangıç belirsiz; ':'')+'Yağışlı model kareleri '+label(times[win.first])+' → '+label(times[win.last])+(win.openEnd?' (bitiş belirsiz)':'');}else out+=' · Ardışık yağış aralığı saptanmadı.'}
 n.textContent=out;
}
renderPoint=function(){ullRainPoint();if(layer===ullRainKey)ullRainPointUpdate()};

legend();fitPlayer();sync();atlasSyncTempPreview();draw();
})();
