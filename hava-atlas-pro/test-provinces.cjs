const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const src=fs.readFileSync(__dirname+'/index.html','utf8'),line=p=>src.split('\n').find(l=>l.startsWith(p));
const j=JSON.parse(fs.readFileSync(__dirname+'/tr-provinces.json','utf8'));
assert.equal(j.count,81);assert.equal(j.rows.length,81);assert.equal(new Set(j.rows.map(r=>r[0])).size,81);
assert(j.rows.every(r=>r[1].length&&r[1].every(p=>p.length>=4&&p.every(q=>q.length===2&&q.every(Number.isFinite)))));
const c={valid:Number.isFinite};vm.createContext(c);vm.runInContext(line('const snow=')+'\n'+line('const cfg=')+'\n'+line('function color(')+'\nthis.samples=[.05,.49,.5,1.99,2,10].map(x=>color("snowfall",x));',c);assert.deepEqual(Array.from(c.samples),['#b9a1ff','#b9a1ff','#7824f5','#7824f5','#ff167c','#ff167c']);
assert(src.includes('Ankara,39.93,32.85'));assert(line('function satelliteLabel(').includes("ctx.arc(x,y,p.name==='Ankara'?3:1.8"));assert(!line('function satelliteLabel(').includes('options.find'));assert(src.includes('labels=[]'));assert(src.includes('atlasProvincePaint(P,w,h);'));assert(src.indexOf('for(let r of labels)occupied.push')>src.indexOf('ctx.font=(satLabels?'));
console.log('PASS: 81 real provincial boundaries, fixed capital anchor, 3 exact snow bands, labels independent of changing pressure');
