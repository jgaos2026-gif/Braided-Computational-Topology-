(function(){
  'use strict';
  const BRAID_ID='OASIS_UNIVERSAL_BRAID';
  const STITCH_KEY='trench-city-braid-stitch-v1';
  const braidState=document.getElementById('braidState');
  const installButton=document.getElementById('installApp');
  let installPrompt=null,revision=0;
  async function digest(value){const bytes=new TextEncoder().encode(JSON.stringify(value));const hash=await crypto.subtle.digest('SHA-256',bytes);return [...new Uint8Array(hash)].map(byte=>byte.toString(16).padStart(2,'0')).join('')}
  function newLineage(){return crypto.randomUUID?crypto.randomUUID():`tc-${Date.now()}-${Math.random().toString(16).slice(2)}`}
  async function stitch(payload){
    const prior=JSON.parse(localStorage.getItem(STITCH_KEY)||'null');
    const record={schema:'OASIS-TRENCH-STITCH-1',braidId:BRAID_ID,lineageId:prior?.lineageId||newLineage(),revision:Math.max(prior?.revision||0,revision)+1,previousHash:prior?.checkpointHash||'GENESIS',savedAt:new Date().toISOString(),payload};
    record.checkpointHash=await digest(record);revision=record.revision;localStorage.setItem(STITCH_KEY,JSON.stringify(record));return record;
  }
  async function connect(){
    try{
      const [manifestResponse,subsystemsResponse]=await Promise.all([fetch('/api/vr-manifest'),fetch('/api/subsystems')]);
      if(!manifestResponse.ok)throw new Error('manifest unavailable');
      const manifest=await manifestResponse.json();
      if(manifest.id!==BRAID_ID||manifest.protocol!=='OASIS-WEBXR-1')throw new Error('braid identity mismatch');
      const subsystems=subsystemsResponse.ok?await subsystemsResponse.json():null;
      await stitch({type:'BRAID_CONNECTION',manifest:{id:manifest.id,protocol:manifest.protocol,securityBoundary:manifest.securityBoundary},subsystemsAvailable:Boolean(subsystems)});
      braidState.textContent='Universal Braid connected';braidState.dataset.state='connected';
    }catch(_error){
      await stitch({type:'BRAID_OFFLINE',mode:'LOCAL_CONTINUITY'});
      braidState.textContent='Braid offline · local stitch active';braidState.dataset.state='offline';
    }
  }
  addEventListener('trench:state-change',event=>{stitch({type:'WORLD_STATE',state:event.detail}).catch(()=>{braidState.textContent='Stitch checkpoint failed'})});
  addEventListener('beforeinstallprompt',event=>{event.preventDefault();installPrompt=event;installButton.hidden=false});
  installButton.addEventListener('click',async()=>{if(!installPrompt)return;installPrompt.prompt();await installPrompt.userChoice;installPrompt=null;installButton.hidden=true});
  addEventListener('appinstalled',()=>{braidState.textContent='Trench City app installed'});
  if('serviceWorker'in navigator)navigator.serviceWorker.register('trench-city-sw.js').catch(()=>{braidState.textContent='App cache unavailable'});
  connect();
})();
