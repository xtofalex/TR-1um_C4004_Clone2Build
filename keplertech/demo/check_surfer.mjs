import assert from 'node:assert/strict';
import fs from 'node:fs';
import crypto from 'node:crypto';
import vm from 'node:vm';
import {parseCursor,nearestCycle} from '../docs/surfer/time.mjs';

assert.equal(parseCursor('(waves: Some((cursor: Some((1, [111000])),)))'),111000);
assert.equal(parseCursor('cursor: Some((1, [5, 1,],),)'),4294967301);
assert.equal(parseCursor('cursor: Some((0, []))'),0);
assert.equal(parseCursor('cursor: Some((-1, [1]))'),null);
assert.equal(parseCursor('cursor: None'),null);
assert.equal(parseCursor('cursor: Some((1, [4294967296]))'),null);
assert.equal(nearestCycle([31000,41000,51000],46001),2);
assert.equal(nearestCycle([31000,41000,51000],0),0);
const base=new URL('../docs/surfer/',import.meta.url);
const manifest=JSON.parse(fs.readFileSync(new URL('distribution.json',base)));
for(const [file,expected] of Object.entries(manifest.files)){
  assert.equal(crypto.createHash('sha256').update(fs.readFileSync(new URL(file,base))).digest('hex'),expected);
}
const wasm=new WebAssembly.Module(fs.readFileSync(new URL('surfer_bg.wasm',base)));
const exports=WebAssembly.Module.exports(wasm).map(x=>x.name);
for(const name of ['start_wcp','next_wcp_sc_message','handle_wcp_cs_message','get_state','inject_message'])assert(exports.includes(name),name);

// Test the adapter against a deterministic WCP endpoint; the actual WebGL
// viewer still requires a real browser for visual/runtime verification.
let waiting=null,queue=[],handlers={},commands=[],messages=[],intervals=[],timestamp=111000;
const push=message=>{const encoded=JSON.stringify(message);if(waiting){const resolve=waiting;waiting=null;resolve(encoded);}else queue.push(encoded);};
const window={addEventListener:(kind,fn)=>handlers[kind]=fn};
const error={textContent:''};
const parent={postMessage:message=>messages.push(message)};
const command=async encoded=>{const m=JSON.parse(encoded);commands.push(m);
  if(m.type==='greeting')push({type:'greeting',version:'0',commands:[]});
  else{if(m.command==='set_cursor')timestamp=m.timestamp;push({type:'response',command:m.command==='add_variables'?'add_variables':'ack',ids:[]});if(m.command==='load')push({type:'event',event:'waveforms_loaded'});}
};
const context=vm.createContext({window,parent,location:{origin:'https://demo.test',href:'https://demo.test/surfer/'},document:{hidden:false,getElementById:()=>error},
  URL,Blob,console,Date,JSON,Number,Promise,setInterval:fn=>intervals.push(fn),
  init:async()=>{},start_wcp:async()=>{},get_state:async()=>`cursor: Some((1, [${timestamp}]))`,
  handle_wcp_cs_message:command,next_wcp_sc_message:()=>queue.length?Promise.resolve(queue.shift()):new Promise(resolve=>waiting=resolve),
  inject_message:encoded=>{if(JSON.parse(encoded).LoadWaveformFileFromUrl)push({type:'event',event:'waveforms_loaded'});},parseCursor});
const source=fs.readFileSync(new URL('bridge.mjs',base),'utf8').replace(/^import .*?;\n/gm,'');
await vm.runInContext('(async()=>{'+source+'})()',context);
const tick=async()=>{for(let i=0;i<30;i++)await new Promise(resolve=>setImmediate(resolve));};
await tick();assert(messages.some(m=>m.kind==='ready'));
handlers.message({source:parent,origin:'https://demo.test',data:{channel:'cex-surfer',kind:'configure',url:'https://demo.test/replay.vcd',signals:['replay_demo.clk'],timestamp:111000,stateDifferenceTime:91000,failureTime:111000,start:30000,end:120000}});
await tick();assert(messages.some(m=>m.kind==='loaded'));
assert(commands.some(c=>c.command==='add_variables'));
assert(commands.some(c=>c.command==='set_viewport_range'));
assert(commands.some(c=>c.command==='set_cursor'&&c.timestamp===111000));
await intervals[0]();timestamp=94500;await intervals[0]();
assert(messages.some(m=>m.kind==='cursor'&&m.timestamp===94500));
handlers.message({source:parent,origin:'https://demo.test',data:{channel:'cex-surfer',kind:'cursor',timestamp:91000}});
await tick();assert.equal(timestamp,91000);
console.log('PASS: Surfer binary integrity/exports, WCP handshake, trace setup, cursor synchronization, and timestamp parsing');
