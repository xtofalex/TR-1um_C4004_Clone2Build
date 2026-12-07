// Exercise the generated demo's control logic in Node, without a browser.
// SVG geometry, layout and pointer interactions still need a browser check.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const html = fs.readFileSync(process.argv[2] ?? 'keplertech/docs/cex-demo.html', 'utf8');
const script = html.match(/<script>([\s\S]*)<\/script>/)[1];
class Element {
  constructor() { this.style={}; this.dataset={}; this.innerHTML=''; this.textContent=''; this.value=''; this.classList={toggle(){}}; }
  addEventListener() {}
  querySelector() {
    const viewBox = this.innerHTML.match(/viewBox="([^"]+)"/)?.[1];
    return {getAttribute:()=>viewBox, setAttribute(){}, addEventListener(){}};
  }
  querySelectorAll() { return []; }
}
const elements = new Map();
for (const match of html.matchAll(/\bid="([^"]+)"/g)) elements.set(match[1],new Element());
const buttons = {};
for(const attribute of ['source','fit','focus']) {
  buttons[attribute]=[0,1].map(side=>{const el=new Element();el.dataset[attribute]=String(side);return el;});
}
const document = {
  getElementById:id=>{assert(elements.has(id),`Missing element ${id}`);return elements.get(id);},
  querySelectorAll:selector=>buttons[selector.match(/data-(\w+)/)[1]],
  addEventListener(){},
};
const listeners=new Map(),posts=[];
elements.get('surferFrame').contentWindow={postMessage:(data,origin)=>posts.push({data,origin})};
const location={origin:'https://demo.test',href:'https://demo.test/project/',protocol:'https:',search:''};
const window={addEventListener:(type,fn)=>listeners.set(type,fn),open(){}};
const context=vm.createContext({document,window,location,URL,URLSearchParams,Blob,console,setInterval,clearInterval,setTimeout});
vm.runInContext(script,context,{timeout:10000});
const evaluate=code=>vm.runInContext(code,context,{timeout:10000});
assert.match(elements.get('cycleLabel').textContent,/Cycle 8/);
assert.equal(elements.get('referenceValue').textContent,'0x1');
assert.equal(elements.get('candidateValue').textContent,'0x0');
elements.get('previous').onclick();
assert.match(elements.get('cycleLabel').textContent,/Cycle 7/);
assert.equal(elements.get('verdict').textContent,'bus_d agrees');
elements.get('divergence').onclick();
assert.equal(evaluate('cycle'),6);
assert.equal(elements.get('selectedName').textContent,'u_core.pc_init_n');
assert.equal(elements.get('referenceValue').textContent,'1');
assert.equal(elements.get('candidateValue').textContent,'0');
assert.match(elements.get('sourceLocation').innerHTML,/Assignment/);
assert.match(elements.get('timeline').innerHTML,/class="current diff"/);
buttons.source[0].onclick();
const refWrites=evaluate("DATA.sides[0].signals['u_core.pc_init_n'].writes");
const candWrites=evaluate("DATA.sides[1].signals['u_core.pc_init_n'].writes");
assert(refWrites.length>candWrites.length,'Reference retains an assignment removed in candidate');
elements.get('sourceLocation').onchange({target:{value:String(refWrites.at(-1))}});
assert.match(elements.get('source').innerHTML,/pc_init_n/);
const removedWrite=refWrites.find(line=>!candWrites.includes(line));
assert(removedWrite,'Missing assignment has a source location');
elements.get('sourceLocation').onchange({target:{value:String(removedWrite)}});
buttons.source[1].onclick();
assert.equal(evaluate('sourceLine'),removedWrite);
assert.match(elements.get('sourceLocation').innerHTML,/Compared location/);
elements.get('failure').onclick();
assert.equal(evaluate('cycle'),8);
assert.equal(elements.get('selectedName').textContent,'bus_d');
evaluate("showCycle(0); choose('u_core.sram_do')");
assert.equal(elements.get('referenceValue').textContent,'XXXX');
assert.match(elements.get('selectionNote').textContent,/unknown/);
evaluate("choose('u_core.cur_pc_l'); showCycle(8)");
assert.equal(elements.get('referenceValue').textContent,'0x1');
assert.equal(elements.get('candidateValue').textContent,'0x0');
console.log('PASS: cycle stepping, mismatch jump, earlier state difference, timeline, source selection, and X values');

elements.get('openWave').onclick();
assert.equal(elements.get('surferFrame').src,'https://demo.test/project/surfer/');
const receive=(kind,extra={})=>listeners.get('message')({source:elements.get('surferFrame').contentWindow,origin:location.origin,data:{channel:'cex-surfer',kind,...extra}});
receive('ready');
const config=posts.at(-1).data;
assert.equal(config.kind,'configure');
assert(config.signals.includes('replay_demo.reference.u_core.pc_init_n'));
assert(config.signals.includes('replay_demo.candidate.u_core.pc_init_n'));
assert.equal(config.url,'https://demo.test/project/replay.vcd');
assert.match(evaluate('DATA.waveform.vcd'),/\$scope module candidate \$end/);
assert.equal(config.failureTime,111000);
receive('loaded');
assert.equal(elements.get('addWave').disabled,false);
evaluate('showCycle(6)');
assert.equal(posts.at(-1).data.timestamp,91000);
receive('cursor',{timestamp:94500});
assert.equal(evaluate('cycle'),6);
assert.match(elements.get('waveStatus').textContent,/94.50 ns/);
assert.match(elements.get('waveStatus').textContent,/91.00 ns/);
const before=evaluate('cycle');
listeners.get('message')({source:elements.get('surferFrame').contentWindow,origin:'https://other.test',data:{channel:'cex-surfer',kind:'cursor',timestamp:31000}});
assert.equal(evaluate('cycle'),before);
evaluate("choose('u_core.buf_l')");
assert.equal(posts.at(-1).data.kind,'add-signals');
assert.equal(posts.at(-1).data.signals.length,2);
console.log('PASS: Surfer configuration, paired signals, cursor/cycle mapping, signal selection, and origin validation');

// The standalone file embeds the same transport-independent adapter used by
// future hosts. The display is selected from API-generated snapshots.
assert(html.includes(fs.readFileSync('keplertech/demo/time_adapter.js','utf8')),'Rebuild the demo after changing its time adapter');
assert.equal(evaluate('window.cexReplay'),evaluate('timeSelection'));
evaluate('window.cexReplay.set_time(94500)');
assert.equal(evaluate('cycle'),6);
assert.match(elements.get('sampleLabel').textContent,/Sample 91.00 ns · cursor 94.50 ns/);
for(let side=0;side<2;side++){
  const snapshot=evaluate(`DATA.sides[${side}].snapshots[6]`);
  assert.equal(snapshot.response,'signal_values_response');
  assert.equal(snapshot.time,'91000');assert.equal(snapshot.unit,'ps');
  const state=snapshot.items.find(item=>item.label==='u_core.pc_init_n');
  assert.equal(state.value,side===0?'1':'0');
  assert.equal(state.reference,'1');
  assert(elements.get('view'+side).innerHTML.includes(`u_core.pc_init_n = ${state.value} (ref ${state.reference})`));
  const snapshots=evaluate(`DATA.sides[${side}].snapshots`);
  snapshots.forEach((s,c)=>{
    assert.equal(s.time,String(evaluate(`DATA.waveform.sampleTimesPs[${c}]`)));
    const addresses=s.items.map(i=>JSON.stringify([i.id_path,i.term_id,i.bit??null]));
    assert.equal(new Set(addresses).size,addresses.length,'One binding per canonical net');
  });
}
const count=posts.length;
receive('cursor',{timestamp:94500});assert.equal(posts.length,count,'Cursor feedback does not send an echo');
receive('cursor',{timestamp:-1});assert.equal(evaluate('cycle'),6);
receive('cursor',{timestamp:Number.MAX_SAFE_INTEGER+1});assert.equal(evaluate('cycle'),6);
evaluate(`DATA.sides.forEach(side=>side.signals.adapter_fixture={width:4,msb:0,lsb:3,values:Array(DATA.cycles).fill(null),writes:[]}); choose('adapter_fixture');`);
assert.equal(elements.get('referenceValue').textContent,'unavailable');
assert.match(elements.get('selectionNote').textContent,/distinct from X\/Z/);
evaluate(`DATA.sides[0].signals.adapter_fixture.values[6]='X01Z'`);
assert.equal(evaluate("raw(0,'adapter_fixture[0]')"),'X');
assert.equal(evaluate("raw(0,'adapter_fixture[3]')"),'Z');
evaluate('delete DATA.sides[1].signals.adapter_fixture; updateInspector()');
assert.equal(elements.get('candidateValue').textContent,'—');
assert.match(elements.get('selectionNote').textContent,/only one side/);
console.log('PASS: public time adapter, both API snapshots/frames, duplicate bindings, feedback safety, X/Z, unavailable and absent signals');
