import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const file = readFileSync(new URL('../submission.wasm', import.meta.url));
assert(file.length < 262145);
const mod = new WebAssembly.Module(file);
assert.deepEqual(WebAssembly.Module.imports(mod), []);
const {memory,solve} = new WebAssembly.Instance(mod).exports;
assert.equal(memory.buffer.byteLength, 2 * 65536);
assert.equal(solve.length,4);
const decode = new TextDecoder('utf-8',{fatal:true});
let runs=0;
function run(src,start=1024,dest=65536){
  const data = new TextEncoder().encode(src);
  const need=Math.max(dest+4096,start+data.length);
  if(need>memory.buffer.byteLength)memory.grow(Math.ceil((need-memory.buffer.byteLength)/65536));
  new Uint8Array(memory.buffer).set(data,start);
  const n=solve(start,data.length,dest,512000);
  assert(n>0 && n<=512000,'invalid response length '+n);
  const result=JSON.parse(decode.decode(new Uint8Array(memory.buffer,dest,n)));
  assert(Number.isInteger(result.row_count));
  result.issues.forEach(x=>{
    assert(['warning','error'].includes(x.severity));
    assert(x.message.length>6 && x.row>=2 && x.row<=result.row_count+1);
  });
  runs++;
  return [result.row_count, result.issues.map(x=>[x.row,x.severity,x.code])];
}
const sample = 'manufacturer,manufacturer part number,qty,refs\r\n"West, Inc.",T3,2,"D1,D2"\r\n"North ""B""",T3,1,D2\nA,,0,Y9\nB,XYZ,2\n';
const oracle=[4,[[3,'warning','REPEATED_MPN'],[3,'error','DUPLICATE_REFERENCE'],
                 [4,'error','MISSING_MPN'],[4,'error','INVALID_QUANTITY'],
                 [5,'error','FIELD_COUNT_MISMATCH']]];
for(const pos of [[0,20000],[4096,0],[512,512],[17,33],[170000,700000]]){
  assert.deepEqual(run(sample,...pos),oracle);
}
for(const sep of [',',';','\t']){
  for(const end of ['\r\n','\n','\r']){
    let header=['Mfr Part No.','Mfg','Quantity per board','Reference Designators','Note'];
    let rows=[header,['B9','"Café, Norte; Ltd"','003','"A1 A2 A3"','"a\nbranch"'],
      ['B8','"Lamp ""S"""','1','a1','ok'],['L1','','-1','D1','']];
    let source='\uFEFF'+rows.map(r=>r.join(sep)).join(end);
    assert.deepEqual(run(source),[3,[[3,'error','DUPLICATE_REFERENCE'],
        [4,'warning','MISSING_MANUFACTURER'],[4,'error','INVALID_QUANTITY']]]);
  }
}
for (const q of ['-2','0','000','3.5','NaN','1e6','','+2']){
  assert.deepEqual(run('MPN,Manufacturer,QTY,RefDes\nABC,X,'+q+',L1'),[1,[[2,'error','INVALID_QUANTITY']]]);
}
assert.deepEqual(run(''),[0,[]]);
assert.deepEqual(run('MPN,Manufacturer,QTY,RefDes\n'),[0,[]]);
assert.deepEqual(run('MPN,Manufacturer,QTY,RefDes\nQ,X,1,\n,,1,T\n'),[2,[[3,'error','MISSING_MPN'],[3,'warning','MISSING_MANUFACTURER']]]);
assert.equal(solve(0,0,1000,3),0);
assert.equal(solve(-1,10,50,60),0);
for(let i=0;i<100;i++)assert.deepEqual(run(sample),oracle);
const bulk=Array.from({length:5000},(_,i)=>['U'+i,'Co',1,'J'+i].join(',')).join('\n');
assert.deepEqual(run('MPN,MFR,qty,ref\n'+bulk,150000,270000),[5000,[]]);
console.log('ok',runs,'reports, 5000-row stress test, zero imports, short-output and bounds checks');
