const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const s=fs.readFileSync(__dirname+'/wrf-viewer.js','utf8'),h=fs.readFileSync(__dirname+'/index.html','utf8');
let opened=0,loaded=0,closed=0,stopped=0;
const dialog={open:false,showModal(){this.open=true;opened++},close(){this.open=false;closed++}};
const nodes={wrfDialog:dialog,wrfClose:{},ownWrfLoad:{click(){loaded++}}};
const ctx={document:{getElementById:id=>nodes[id]},stop(){stopped++}};
vm.createContext(ctx);vm.runInContext(s,ctx);ctx.openWRF();assert.equal(opened,1);assert.equal(loaded,1);assert.equal(stopped,1);ctx.openWRF();assert.equal(opened,1);nodes.wrfClose.onclick();assert.equal(closed,1);
const panel=h.match(/<dialog id="wrfDialog"[\s\S]*?<\/dialog>/)[0];assert(!panel.includes('href='));assert(!panel.includes('climaturk.com'));assert(!panel.includes('mgm.gov.tr'));assert(panel.includes('ownWrfCanvas'));assert(panel.includes('ownWrfSlots'));assert(h.includes('WRF-ARW · 9 / 3 km'));assert(h.includes("if($('model').value==='wrf_viewer'){$('model').value=model;openWRF();return}"));assert(h.includes('wrf-atlas/published/'));assert(h.includes("'ecmwf/latest':'latest'"));assert(panel.includes('ownWrfGps'));assert(panel.includes('WRF-ECMWF'));assert(h.includes('navigator.geolocation.getCurrentPosition'));assert(h.includes('Geçerli koşum yok.'));console.log('PASS: WRF opens internally, automatic feed lookup, no third-party navigation, original model restored');
