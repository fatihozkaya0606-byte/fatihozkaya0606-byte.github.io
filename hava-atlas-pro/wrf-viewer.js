'use strict';
// Open an independent, in-app WRF map; never navigate to a third-party site.
function openWRF(){
 const dlg=document.getElementById('wrfDialog');
 if(!dlg||dlg.open)return;
 if(typeof stop==='function')stop();
 dlg.showModal();
 document.getElementById('ownWrfLoad')?.click();
}
(function(){
 const el=id=>document.getElementById(id),dlg=el('wrfDialog');
 el('wrfClose').onclick=()=>dlg.close();
})();
