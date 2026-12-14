const test = require('node:test');
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync(__dirname + '/../index.html','utf8');
const draws = require('../data/draws.json');
// 本体の計算部分を DOM なしで実行する。
const section = (start,end) => html.slice(html.indexOf(start),html.indexOf(end));
const load = new Function(
  section('const STRATS=', 'const st=') +
  section('const mulberry=', 'function renderTop()') +
  section('function evaluate(', 'function clearTest()') +
  'return {STRATS,mulberry,gen,tickets,stats,sumRange,evaluate}'
);
const {STRATS,mulberry,gen,tickets,stats,sumRange,evaluate}=load();
const s=stats(draws,100),range=sumRange(draws),empty=new Set();
const make=(id,count,pin=[],ban=[])=>tickets(s,id,mulberry(42),new Set(pin),new Set(ban),count,range);

test('全方式で数字を分散し、1口目は従来と同じ',()=>{
  for(const {id} of STRATS){
    for(const count of [1,3,5]){
      const lines=make(id,count);
      assert.deepEqual(lines[0],gen(s,id,mulberry(42),empty,empty,range));
      assert.equal(new Set(lines.flat()).size,count*5);
      for(const line of lines){
        assert.equal(line.length,5);
        assert.ok(line.every((v,i)=>v>=1&&v<=31&&(!i||v>line[i-1])));
      }
    }
  }
});

test('固定・除外を守り、作れる組が足りないときは重複や不完全な口を出さない',()=>{
  const pin=[1,2,3,4],ban=Array.from({length:25},(_,i)=>i+7);
  for(const {id} of STRATS){
    assert.deepEqual(make(id,5,pin,ban).sort(),[[1,2,3,4,5],[1,2,3,4,6]]);
    assert.deepEqual(make(id,5,pin,[5,6,...ban]),[]);
    assert.equal(new Set(make(id,5,[],ban).map(p=>p.join())).size,5);
  }
});

test('本数字の全組合せについて4等以上の件数を検算',()=>{
  const lines=make('bal',5);
  let total=0,hits=[0,0,0];
  for(let a=1;a<=27;a++)for(let b=a+1;b<=28;b++)for(let c=b+1;c<=29;c++)
  for(let d=c+1;d<=30;d++)for(let e=d+1;e<=31;e++){
    const target=[a,b,c,d,e];
    total++;
    const first=lines.findIndex(p=>p.filter(v=>target.includes(v)).length>=3);
    if(first>=0)[1,3,5].forEach((count,i)=>{if(first<count)hits[i]++});
  }
  assert.equal(total,169911);
  assert.deepEqual(hits,[3381,10143,16905]);
});

test('検証は対象回より前の履歴だけを使い、同じ条件なら再現できる',()=>{
  const hist=draws.slice(-101);
  const result=evaluate(hist,20,3);
  assert.deepEqual(result,evaluate(hist,20,3));
  const checks=[];
  const verify=new Function('stats','sumRange','STRATS','mulberry','tickets','sum',
    section('function evaluate(', 'function clearTest()')+'return evaluate');
  const observe=fn=>(past,...args)=>{
    const t=1+Math.floor(checks.length/2);
    assert.deepEqual(past,hist.slice(0,t));
    checks.push(fn.name);
    return fn(past,...args);
  };
  const run=verify(observe(stats),observe(sumRange),STRATS,mulberry,tickets,a=>a.reduce((x,y)=>x+y,0));
  assert.deepEqual(run(hist,20,3),result);
  assert.equal(checks.length,200);
  assert.equal(result.n,100);
});
