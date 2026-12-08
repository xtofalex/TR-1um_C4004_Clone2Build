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
    this.svg={events:{},getAttribute:()=>viewBox, setAttribute(){},setPointerCapture(){},getBoundingClientRect:()=>({width:600,height:420}),addEventListener(kind,fn){this.events[kind]=fn;}};return this.svg;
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
assert.match(elements.get('surferFrame').src,/^https:\/\/demo\.test\/project\/surfer\/\?replay=/);
const receive=(kind,extra={})=>listeners.get('message')({source:elements.get('surferFrame').contentWindow,origin:location.origin,data:{channel:'cex-surfer',kind,...extra}});
receive('ready');
const config=posts.at(-1).data;
assert.equal(config.kind,'configure');
assert(config.signals.includes('replay_demo.reference.u_core.pc_init_n'));
assert(config.signals.includes('replay_demo.netlist_candidate.u_core.pc_init_n'));
assert.match(config.url,/^https:\/\/demo\.test\/project\/replay\.vcd\?replay=/);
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

// Netlist replay adds the anonymous intermediates on the candidate only.
assert(evaluate('DATA.netlistReplay.output_four_state_match'));
assert.equal(evaluate('DATA.netlistReplay.output_bit_checks'),108);
assert.equal(evaluate('DATA.netlistReplay.named_bit_samples_checked'),1908);
assert.match(elements.get('coverage1').textContent,/60\/60/);
const generated=evaluate("Object.keys(DATA.sides[1].signals).find(name=>DATA.sides[1].signals[name].anonymous && DATA.sides[1].signals[name].origin==='structural simulation' && DATA.sides[1].frames[6].includes('data-signal=\"'+name+'\"'))");
assert(generated,'A drawn anonymous signal has a structural capture');
evaluate(`choose(${JSON.stringify(generated)}); showCycle(6)`);
assert.match(elements.get('captureInfo').textContent,/structural simulation.*generated net ID/);
assert.equal(elements.get('referenceValue').textContent,'—','Anonymous IDs are never matched across independent elaborations');
assert.notEqual(elements.get('candidateValue').textContent,'unavailable');
assert(posts.findLast(p=>p.data.kind==='add-signals').data.signals[0].startsWith('replay_demo.netlist_candidate.'));
for(const side of evaluate('DATA.sides'))side.coverage.forEach(c=>assert(c.valued<=c.drawn));
evaluate('DATA.sides[1].coverage').forEach(c=>assert.equal(c.drawn,c.valued));
console.log('PASS: ID-mapped structural replay, four-state output validation, every candidate drawn net valued, and anonymous waveform selection');
const wavePaths=new Set(),scope=[];
for(const line of evaluate('DATA.waveform.vcd').split('\n')){
  const parts=line.trim().split(/\s+/);
  if(parts[0]==='$scope')scope.push(parts[2]);
  else if(parts[0]==='$upscope')scope.pop();
  else if(parts[0]==='$var')wavePaths.add([...scope,parts[4]].join('.'));
  else if(parts[0]==='$enddefinitions')break;
}
for(const entry of Object.values(evaluate('DATA.sides[1].signals'))){
  if(entry.origin==='structural simulation')assert(wavePaths.has(entry.waveformPath),`Missing mapped waveform ${entry.waveformPath}`);
}
const mapping=JSON.parse(fs.readFileSync('keplertech/docs/netlist-mapping.json','utf8'));
assert.equal(mapping.elaboration,evaluate('DATA.netlistReplay.elaboration'));
for(const net of mapping.nets.filter(n=>n.unavailable)){
  assert.equal(net.unavailable,'unconnected net omitted by simulator');
  assert(net.pins.every(p=>p.address===null));
}
console.log('PASS: exported signal paths exist in the downloadable VCD; omitted nets are explicitly disconnected');

evaluate(`choose(${JSON.stringify(generated)})`);
assert.match(elements.get('waveSelectionStatus').textContent,/Selecting/);
receive('signals-selected',{selection:generated,signals:['mapped-variable']});
assert.match(elements.get('waveSelectionStatus').textContent,/focused and brought into view/);
receive('signal-error',{selection:'old-selection',message:'stale error'});
assert(!elements.get('waveSelectionStatus').textContent.includes('stale error'));
receive('signal-error',{selection:generated,message:'Waveform signal not found'});
assert.match(elements.get('waveSelectionStatus').textContent,/Could not select.*not found/);
console.log('PASS: waveform selection feedback, stale replies and visible missing-signal errors');

const target={dataset:{signal:generated}};
const svg=elements.get('view1').svg;
const event={button:0,clientX:10,clientY:20,pointerId:1,target:{closest:()=>target}};
evaluate("choose('bus_d')");
svg.events.pointerdown(event);svg.events.pointerup(event);
assert.equal(evaluate('selected'),generated,'A pointer click selects the signal hit at pointer-down');
evaluate("choose('bus_d')");
svg.events.pointerdown(event);svg.events.pointermove({...event,clientX:30});svg.events.pointerup(event);
assert.equal(evaluate('selected'),'bus_d','Panning never selects a wire');
svg.events.click({...event,detail:0});assert.equal(evaluate('selected'),generated,'Accessibility clicks select the focused schematic control');
console.log('PASS: pointer selection, pan suppression and accessible schematic clicks');
let anonymousLabels=0;
for(const svg of evaluate('DATA.sides[1].frames'))for(const group of svg.matchAll(/<g\b([^>]*)>/g)){
  const name=group[1].match(/data-signal="([^"]+)"/)?.[1];
  if(!name||!evaluate(`DATA.sides[1].signals[${JSON.stringify(name)}]?.anonymous`))continue;
  const label=group[1].match(/data-label="([^"]*)"/)?.[1];
  assert.match(label,/^(?:[01XZ]+|unavailable)$/,'Anonymous wire labels contain only captured values');
  anonymousLabels++;
}
assert(anonymousLabels>0);
console.log('PASS: anonymous wire labels show values only while their signal mappings remain intact');
for(const side of evaluate('DATA.sides'))for(const svg of side.frames){
  const tags=[...svg.matchAll(/<g\b([^>]*)>/g)].map(match=>match[1]);
  assert(tags.some(attrs=>/class="constant"/.test(attrs)&&/data-value="0"/.test(attrs)&&/data-scope-id-path=""/.test(attrs)),
    'The original inverter cone has an explicit top-level constant-zero source');
  assert(tags.some(attrs=>/class="net"/.test(attrs)&&/data-constant="0"/.test(attrs)),
    'A structural constant is identified as the wire driver');
}
console.log('PASS: structural constant sources retained in both schematic panels at every cycle');
