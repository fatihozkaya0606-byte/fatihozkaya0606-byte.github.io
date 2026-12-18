const assert=require('node:assert/strict');const fs=require('node:fs');const vm=require('node:vm');const src=fs.readFileSync(__dirname+'/index.html','utf8');
const line=(prefix)=>{const x=src.split('\n').find(s=>s.startsWith(prefix));assert(x,prefix);return x};
const ctx={valid:Number.isFinite};vm.createContext(ctx);
vm.runInContext(line('const snow=')+'\n'+line('const cfg=')+'\n'+line('function color(')+'\nthis.result={depth:[30,50,100,200].map(v=>color("snow_depth",v)),stops:cfg.snow_depth.stops.slice(),rate:snow.stops.slice()}',ctx);
assert(ctx.result.stops.includes(100));assert(ctx.result.stops.includes(200));assert.equal(new Set(ctx.result.depth).size,4);
assert(!src.includes('overviewSnowDepth'));assert(line('function draw(').includes("layer==='winter'||layer==='winter_snow'?'snowfall'"));assert(line('function draw(').includes("ctx.clip(mask)"));assert(line('function legend(').includes('Kar cm/sa'));assert(!line('function legend(').includes('depthMode'));assert(line('function atlasOverviewPixel(').includes("co=atlasPrecipPaintColor('snowfall',snowRate)"));assert(line('function draw(').includes('atlasTempCtx.putImageData'));assert(src.includes("k==='snow_depth'&&(v<0||v===32767)"));console.log('PASS: overview rate, standalone 200cm depth, sea masking, invalid depth guard');
const motion={};vm.createContext(motion);vm.runInContext(line('function atlasPrecipAlpha(')+'\n'+line('function atlasMotionShift('),motion);assert(motion.atlasPrecipAlpha('snowfall',.05,242)<motion.atlasPrecipAlpha('snowfall',1,242));assert.equal(motion.atlasPrecipAlpha('rain',20,240),240);let shift=motion.atlasMotionShift([.2,.3],[.3,.4],400,300);assert(shift[0]>0&&shift[1]>0&&shift[0]<=48&&shift[1]<=36);assert(src.includes("value=\"satellite\" selected"));assert(src.includes("atlasRoadPaint(P,w,h)"));assert(src.includes("atlasPaintTween(f,p)"));console.log('PASS: terrain mode, precipitation contrast and bounded forecast-frame motion');

const flowCtx={};vm.createContext(flowCtx);vm.runInContext(line('function atlasLocalFlow(')+'\n'+line('function atlasFlowAt('),flowCtx);let w=64,h=40,first=new Float32Array(w*h),second=new Float32Array(w*h);for(let y=14;y<25;y++)for(let x=20;x<31;x++){let v=(x-19)*(y-13)/121;first[y*w+x]=v;second[(y+2)*w+x+4]=v}let flow=flowCtx.atlasLocalFlow(first,second,w,h,9,7);let mid=flowCtx.atlasFlowAt(flow,24/63,20/39);assert(mid[0]>1&&mid[1]>0,'local flow follows synthetic moving precipitation');assert(src.includes('atlasWarpWeather(c,f.flow,p)'));assert(src.includes('atlasOverviewPixel(buf,fixedImage.data'));assert(src.includes('ATLAS_LIVE_MS=5000'));console.log('PASS: local motion on translated field, layered terrain overview, live polling preserved');

const shadeCtx={};vm.createContext(shadeCtx);vm.runInContext(line('function atlasPrecipSignal(')+'\n'+line('function atlasShadeWeather('),shadeCtx);let ww=21,hh=7,pixels=new Uint8ClampedArray(ww*hh*4),rates=new Float32Array(ww*hh),kinds=new Uint8Array(ww*hh);for(let y=0;y<hh;y++)for(let x=1;x<ww-1;x++){let j=y*ww+x,k=x<10?1:2;kinds[j]=k;rates[j]=shadeCtx.atlasPrecipSignal(.05+Math.sin(x*.16)**2,k);pixels.set(k===1?[140,12,240,200]:[0,230,24,200],j*4)}let before=pixels.slice();shadeCtx.atlasShadeWeather(pixels,rates,kinds,ww,hh);let changed=0;for(let j=0;j<kinds.length;j++){let p=j*4;assert.equal(pixels[p+3],before[p+3]);if(!kinds[j])assert(pixels.slice(p,p+4).every(v=>v===0));if(kinds[j]===1)assert(pixels[p+2]>pixels[p+1]);if(kinds[j]===2)assert(pixels[p+1]>pixels[p+2]);if(pixels[p]!==before[p]||pixels[p+1]!==before[p+1]||pixels[p+2]!==before[p+2])changed++}assert(changed>10);console.log('PASS: intensity relief changes color without expanding precipitation or altering phase and opacity');

const temperatureCtx={valid:Number.isFinite};vm.createContext(temperatureCtx);
vm.runInContext(['const atlasEuropeTemp=','function atlasTemperatureBand(','function atlasEuropeTempColor(','function atlasTemperatureContourWeight(','function atlasTemperatureEdges(','function atlasPressureLabelFits('].map(line).join('\n')+"\nthis.palette=atlasEuropeTemp;",temperatureCtx);
const p=temperatureCtx.palette,tc=temperatureCtx.atlasEuropeTempColor,band=temperatureCtx.atlasTemperatureBand;
assert.equal(p.stops.length,41);assert.equal(p.colors.length,41);assert.equal(new Set(p.colors).size,41);
for(let i=0;i<p.stops.length;i++){assert.equal(p.stops[i],-40+2*i);assert.match(p.colors[i],/^#[0-9a-f]{6}$/i);assert.equal(tc(p.stops[i]),p.colors[i]);assert.equal(tc(p.stops[i]+1.99),p.colors[i]);assert.equal(band(p.stops[i]),i);}
assert.equal(tc(NaN),null);assert.equal(band(NaN),-1);assert.equal(tc(-60),p.colors[0]);assert.equal(tc(55),p.colors.at(-1));
const rgb=v=>tc(v).slice(1).match(/../g).map(x=>parseInt(x,16));
assert(rgb(-6)[2]>210&&rgb(-6)[2]-rgb(-6)[0]>120,'cold mid-blue remains vivid');
assert(rgb(-14)[0]>rgb(-14)[1]*1.7&&rgb(-14)[2]>rgb(-14)[0],'cold cores use distinct violet, not dark blue');
assert(rgb(4)[1]>140&&rgb(4)[1]>rgb(4)[2]*3&&rgb(6)[1]>170,'positive temperature bands are vivid green rather than muted teal');
assert(rgb(12)[0]>225&&rgb(12)[1]>215&&rgb(12)[2]<55,'warm bands must visibly turn yellow by +12C');
const bands=new Uint8Array([20,20,21,0,20,20,21,0]),tempPixels=new Uint8ClampedArray(8*4);
for(let k=0;k<8;k++)if(bands[k])tempPixels.set([50,150,200,255],k*4);
const tempOriginal=tempPixels.slice(),values=Float32Array.from([-1.4,-.25,.25,NaN,-1.4,-.25,.25,NaN]);temperatureCtx.atlasTemperatureEdges(tempPixels,bands,4,2,values);
assert.equal(tempPixels[4],Math.round(50*.88));assert.equal(tempPixels[8],Math.round(50*.88));assert.equal(tempPixels[20],Math.round(50*.88));assert.deepEqual([...tempPixels.slice(0,4)],[...tempOriginal.slice(0,4)]);assert.deepEqual([...tempPixels.slice(12,16)],[0,0,0,0]);for(let k=0;k<8;k++)assert.equal(tempPixels[k*4+3],tempOriginal[k*4+3]);
const labels=new Map([[988,[40,50]]]);assert(!temperatureCtx.atlasPressureLabelFits(42,52,labels,[]));assert(temperatureCtx.atlasPressureLabelFits(100,80,labels,[]));
assert(line('function draw(').includes('atlasTemperatureEdges(buf,tempBands,cols,rows,tempValues)'));
assert(line('function legend(').includes('atlasEuropeTemp'));assert(line('function legend(').includes('c.stops.filter(v=>v%4===0)'));
console.log('PASS: 41 exact temperature bands, vivid cold/warm anchors, real class contour boundaries, no opacity/data alteration and legible pressure labels');

const zeroCtx={raw:{world:false,size:2,steps:[0,3,6],timeMap:new Map([['analysis',0],['f3',1],['f6',2]]),fields:{snowfall:{scale:100,a:new Int16Array([-32768,-32768,100,200,100,100])}}},model:'gfs_seamless',grid:[0,0,.25,1,2],valid:Number.isFinite};
vm.createContext(zeroCtx);
const rawStart=src.indexOf('function rawValue('),rawEnd=src.indexOf('let gfsHeadCache=',rawStart);
vm.runInContext(line('let fieldMemo=')+'\n'+src.slice(rawStart,rawEnd),zeroCtx);
assert.deepEqual(Array.from(zeroCtx.fields('analysis','accum')),[0,0]);
assert.deepEqual(Array.from(zeroCtx.fields('f3','accum')),[3,6]);
assert.deepEqual(Array.from(zeroCtx.fields('f6','accum')),[6,9]);
assert.equal(zeroCtx.rawValue(0,'analysis','accum'),0);
assert.equal(zeroCtx.rawValue(1,'f6','accum'),9);
assert(line('function slots(').includes('Başlangıç analizi'));
console.log('PASS: a missing instantaneous analysis rate does not invalidate cumulative snowfall; true f000 selection remains distinct');

const rateCtx={};vm.createContext(rateCtx);
vm.runInContext(['function atlasInstantKey(','function atlasInstantParts('].map(line).join('\n'),rateCtx);
const rawFrame={model:'ecmwf_ifs025',run:'2026-12-18T00:00',grid:[31,22,.1,151,261],steps:[105],timeMap:new Map([['valid',0]])};
assert.equal(rateCtx.atlasInstantKey(rawFrame,'valid'),'ecmwf-instant-tr-2026121800-105.json');
assert.equal(rateCtx.atlasInstantKey({...rawFrame,world:true},'valid'),null);
assert.equal(rateCtx.atlasInstantKey({...rawFrame,model:'gfs_seamless'},'valid'),null);
assert.equal(rateCtx.atlasInstantKey(rawFrame,'wrong'),null);
let instantRates=rateCtx.atlasInstantParts(Float32Array.from([3,2,1,.5,5,0,NaN,2]),Float32Array.from([1,5,7,8,3,0,1,0]));
assert.deepEqual([...instantRates.rain.slice(0,6)],[3,0,0,0,5,0]);
assert.deepEqual([...instantRates.snow.slice(0,6)],[0,2,0,0,0,0]);
assert.deepEqual([...instantRates.mix.slice(0,6)],[0,0,1,.5,0,0]);
assert(Number.isNaN(instantRates.rain[6])&&Number.isNaN(instantRates.rain[7]));
assert(src.includes("atlasInstantFor(t):null"));
assert(src.includes("atlasInstantDecode(j,r,t)"));
assert(!line('let fieldMemo=').includes('atlasInstant'), 'interval precipitation and accumulations stay independent');
const v49=fs.readFileSync(__dirname+'/atlas-v49.js','utf8');
const precipitationPalette={};vm.createContext(precipitationPalette);
vm.runInContext("const snow={},cfg={rain:{}};"+v49.split('\n').find(l=>l.startsWith('snow.stops='))+";"+v49.split('\n').find(l=>l.startsWith('cfg.rain.stops='))+";this.snow=snow;this.rain=cfg.rain;",precipitationPalette);
for(const a of [precipitationPalette.snow,precipitationPalette.rain]){assert.equal(a.stops.length,a.colors.length);assert(a.stops.every((v,i)=>i===0||v>a.stops[i-1]));assert(a.colors.every(c=>/^#[0-9a-f]{6}$/i.test(c)))}
assert(precipitationPalette.snow.stops.includes(.15)&&precipitationPalette.snow.stops.includes(.3));
assert(precipitationPalette.rain.stops.includes(1.75)&&precipitationPalette.rain.stops.includes(6));
console.log('PASS: independent instantaneous run/grid/lead key, separate rain/snow/mix, explicit missing data, vivid graduated palettes, accumulated values untouched');
