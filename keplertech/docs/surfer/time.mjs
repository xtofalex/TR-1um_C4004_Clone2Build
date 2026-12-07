// Surfer get_state() returns RON. Its cursor is a num_bigint (sign, u32 limbs).
// This adapter is tied to the checksummed viewer in distribution.json.
export function parseCursor(state){
  if(typeof state!=='string')return null;
  const match=state.match(/\bcursor:\s*Some\(\s*\(\s*(-?1|0)\s*,\s*\[([\d,\s]*)\]\s*,?\s*\)\s*,?\s*\)/);
  if(!match)return null;
  const words=match[2].split(',').map(s=>s.trim()).filter(Boolean).map(Number);
  if(words.some(n=>!Number.isInteger(n)||n<0||n>0xffffffff))return null;
  let value=0n;for(let i=words.length-1;i>=0;i--)value=(value<<32n)+BigInt(words[i]);
  value*=BigInt(match[1]);
  return value>=0n&&value<=BigInt(Number.MAX_SAFE_INTEGER)?Number(value):null;
}
export function nearestCycle(times,timestamp){
  if(!Number.isFinite(timestamp)||!times.length)return null;
  let best=0;for(let i=1;i<times.length;i++)if(Math.abs(times[i]-timestamp)<Math.abs(times[best]-timestamp))best=i;
  return best;
}
