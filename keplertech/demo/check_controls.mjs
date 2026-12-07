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
const context=vm.createContext({document,console,setInterval,clearInterval});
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
