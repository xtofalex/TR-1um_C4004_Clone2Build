// Demo host adapter. Surfer's distributed JS/WASM are unmodified; see distribution.json.
import init, {start_wcp, next_wcp_sc_message, handle_wcp_cs_message, inject_message, get_state} from './surfer.js';
import {parseCursor} from './time.mjs';

const origin=location.origin;
const notify=(kind,extra={})=>parent.postMessage({channel:'cex-surfer',kind,...extra},origin);
const error=document.getElementById('error');
let config=null,loaded=false,lastCursor=null,pendingCursor=null;
let requests=[],active=null,added=new Map(),signalWork=Promise.resolve();
function sendCommand(command){return new Promise((resolve,reject)=>{requests.push({command,resolve,reject});flush();});}
function flush(){if(active||!requests.length)return;active=requests.shift();handle_wcp_cs_message(JSON.stringify({type:'command',...active.command})).catch(fail);}
function fail(reason){error.textContent='Surfer: '+String(reason);notify('error',{message:String(reason)});if(active){active.reject(reason);active=null;}}
window.on_surfer_error=fail;
window.surfer_notify_host=()=>{};
function setCursor(timestamp){if(!Number.isSafeInteger(timestamp)||timestamp<0)return;pendingCursor={timestamp,until:Date.now()+2000};lastCursor=timestamp;return sendCommand({command:'set_cursor',timestamp});}
function addSignals(names,{focus=false,selection=null}={}){
  const work=async()=>{
    const unique=[...new Set(names)];
    if(!unique.length)throw new Error('No captured waveform is mapped to this signal');
    if(focus){
      const current=await sendCommand({command:'get_item_list'});
      for(const [name,id] of added)if(!current.ids.includes(id))added.delete(name);
    }
    for(const name of unique){
      if(added.has(name))continue;
      // The viewer may silently skip an unknown variable. Add individually
      // so each returned opaque item ID is verified against its exact name.
      const response=await sendCommand({command:'add_variables',variables:[name]});
      if(response.command!=='add_variables'||response.ids?.length!==1)throw new Error('Waveform signal not found: '+name);
      added.set(name,response.ids[0]);
    }
    const ids=unique.map(name=>added.get(name));
    if(focus){
      await sendCommand({command:'focus_item',id:ids[0]});
      // Focus only highlights a row. ScrollToItem uses its visible position,
      // never the opaque ID returned by the control protocol.
      await get_state();
      const view=await sendCommand({command:'get_item_list'});
      const index=view.ids.indexOf(ids[0]);
      if(index<0)throw new Error('Selected waveform row is no longer displayed');
      inject_message(JSON.stringify({ScrollToItem:index}));
      await get_state();
      notify('signals-selected',{selection,signals:unique,ids});
    }
  };
  const pending=signalWork.then(work);
  signalWork=pending.catch(()=>{});
  return pending;
}
async function initializeView(){
  if(!config||loaded)return;
  loaded=true;
  try{
    inject_message(JSON.stringify({SetSidePanelVisible:false}));
    await addSignals(config.signals);
    await sendCommand({command:'add_markers',markers:[
      {time:config.stateDifferenceTime,name:'PC validity differs · cycle 6',move_focus:false},
      {time:config.failureTime,name:'First output mismatch · cycle 8',move_focus:false}]});
    await sendCommand({command:'set_viewport_range',start:config.start,end:config.end});
    await setCursor(config.timestamp);
    error.textContent='';notify('loaded');
  }catch(reason){loaded=false;fail(reason);}
}
async function messages(){
  while(true){
    const raw=await next_wcp_sc_message();if(raw===undefined)return;
    const message=JSON.parse(raw);
    if(message.type==='greeting'){notify('ready');continue;}
    if(message.type==='event'&&message.event==='waveforms_loaded'){void initializeView();continue;}
    if(message.type==='response'||message.type==='error'){
      const request=active;active=null;
      if(request){if(message.type==='error')request.reject(new Error(message.message||message.error));else request.resolve(message);}
      else if(message.type==='error')fail(message.message||message.error);
      flush();
    }
  }
}
window.addEventListener('message',event=>{
  if(event.source!==parent||event.origin!==origin||event.data?.channel!=='cex-surfer')return;
  const message=event.data;
  if(message.kind==='configure'&&!config){
    const url=new URL(message.url,location.href);
    if(url.origin!==origin){fail('Waveform must come from the demo site');return;}
    config=message;
    void sendCommand({command:'load',source:url.href}).catch(fail);
  }else if(message.kind==='cursor'&&loaded){void setCursor(message.timestamp).catch(fail);}
  else if(message.kind==='add-signals'&&loaded){
    void addSignals(message.signals,{focus:true,selection:message.selection}).catch(reason=>{
      notify('signal-error',{selection:message.selection,message:String(reason)});
    });
  }
  else if(message.kind==='fit'&&loaded){void sendCommand({command:'set_viewport_range',start:config.start,end:config.end}).catch(fail);}
});
async function poll(){
  if(loaded&&!document.hidden){
    try{
      const timestamp=parseCursor(await get_state());
      if(pendingCursor){if(timestamp===pendingCursor.timestamp||Date.now()>pendingCursor.until)pendingCursor=null;else return;}
      if(timestamp!==null&&timestamp!==lastCursor){lastCursor=timestamp;notify('cursor',{timestamp});}
    }catch(reason){console.warn('Surfer cursor query failed',reason);}
  }
}
try{
  await init({module_or_path:'./surfer_bg.wasm'});
  await start_wcp();
  void messages().catch(fail);
  await handle_wcp_cs_message(JSON.stringify({type:'greeting',version:'0',commands:['waveforms_loaded']}));
  // Queries also request a repaint, allowing the initial WCP setup to run.
  await get_state();
  let busy=false;setInterval(async()=>{if(busy)return;busy=true;try{await poll();}finally{busy=false;}},200);
}catch(reason){fail(reason);}
