const test = require('node:test');
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync(__dirname + '/../index.html','utf8');
const draws = require('../data/draws.json');
// 本体の計算部分を DOM なしで実行する。
const section = (start,end) => html.slice(html.indexOf(start),html.indexOf(end));
const load = new Function(
  section('const STRATS=', 'const st=') +
  section('const mulberry=', 'function renderTop()') +
  section('function* evaluate(', 'let testTimer;') +
  'return {weights,STRATS,mulberry,gen,tickets,stats,sumRange,evaluate}'
);
const {weights,STRATS,mulberry,gen,tickets,stats,sumRange,evaluate}=load();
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
  const result=finish(evaluate(hist,20,3));
  assert.deepEqual(result,finish(evaluate(hist,20,3)));
  const checks=[];
  const verify=new Function('stats','sumRange','STRATS','mulberry','tickets','sum',
    section('function* evaluate(', 'let testTimer;')+'return evaluate');
  const observe=fn=>(past,...args)=>{
    const t=1+Math.floor(checks.length/2);
    assert.deepEqual(past,hist.slice(0,t));
    checks.push(fn.name);
    return fn(past,...args);
  };
  const run=verify(observe(stats),observe(sumRange),STRATS,mulberry,tickets,a=>a.reduce((x,y)=>x+y,0));
  assert.deepEqual(finish(run(hist,20,3)),result);
  assert.equal(checks.length,200);
  assert.equal(result.n,100);
});

const {grade,analyze,historyStats}=new Function(section('function matchLine(', 'function renderAnalysis()')+
  'return {grade,analyze,historyStats}')();
test('結果待ち、全等級、ボーナスを除いた一致数を判定',()=>{
  const result={n:[1,2,3,4,5],b:6};
  assert.equal(grade([1,2,3,4,5],undefined),'結果待ち');
  assert.equal(grade([1,2,3,4,5],result),'1等');
  assert.equal(grade([1,2,3,4,6],result),'2等（ボーナス）');
  assert.equal(grade([1,2,3,4,7],result),'3等');
  assert.equal(grade([1,2,3,6,7],result),'4等');
  assert.equal(grade([1,2,6,7,8],result),'2個一致');
});

test('間隔は回号の差、ペアは本数字のみで集計する',()=>{
  const hist=[
    {r:5,n:[1,2,3,4,5],b:31},
    {r:6,n:[1,2,3,4,6],b:31},
    {r:7,n:[2,3,4,5,6],b:1},
    {r:8,n:[1,2,3,4,6],b:31}
  ];
  const {gaps,pairs}=analyze(hist,1);
  assert.deepEqual(gaps,[1,2]);
  assert.deepEqual(pairs,[{u:2,n:3},{u:3,n:3},{u:4,n:3},{u:6,n:2},{u:5,n:1}]);
  assert.deepEqual(analyze(hist,31),{rounds:[],gaps:[],pairs:[]});
  assert.deepEqual(analyze(hist.slice(-2),1).gaps,[]);
});

function finish(steps){
  let step;
  do{step=steps.next()}while(!step.done);
  return step.value;
}

test('総合予想は各方式の重みを正規化して均等に平均する',()=>{
  const mix=weights(s,'mix');
  const methods=['bal','hot','cold','pull'].map(id=>weights(s,id));
  for(let i=1;i<=31;i++){
    const expected=methods.reduce((a,w)=>a+w[i]/w.reduce((x,y)=>x+y,0)/4,0);
    assert.ok(Math.abs(mix[i]-expected)<1e-12);
  }
});

test('1,000回を25回単位で計算し、履歴が足りなければ利用可能な回だけ検証',()=>{
  const steps=evaluate(draws,100,3,1000);
  assert.deepEqual(steps.next().value,{progress:25,n:1000});
  const {n,out}=finish(steps);
  assert.equal(n,1000);
  assert.equal(out.length,6);
  assert.ok(out.every(x=>x.avg>=0&&x.avg<=5&&x.rate>=0&&x.rate<=100));
  assert.equal(finish(evaluate(draws.slice(0,10),100,3,500)).n,9);
});

const {summarize,validRecord,ledgerKey,favKey}=new Function(
  section('function summarize(', 'function readRows(')+
  'return {summarize,validRecord,ledgerKey,favKey}')();

test('収支は未確定と0円を区別し、購入金額の合計から回収率を出す',()=>{
  assert.equal(summarize([{cost:200,paid:null}]).rate,null);
  assert.deepEqual(summarize([{cost:200,paid:null},{cost:400,paid:0},{cost:600,paid:500}]),
    {cost:1000,paid:500,pending:200,net:-500,rate:50});
  for(const paid of [-1,0.5,'100',Infinity])assert.equal(validRecord(ledgerKey,{r:1,cost:200,paid}),false);
});

test('お気に入りの固定・除外条件を検証',()=>{
  assert.ok(validRecord(favKey,{pin:[1,2],ban:[3]}));
  for(const pin of [[],[1,1],[3],[32],[4,5,6,7,8]])assert.equal(validRecord(favKey,{pin,ban:[3]}),false);
});

const {triples,groupNet,validateBackup,replaceData}=new Function(
  'STRATS','validRecord','ledgerKey','favKey',
  section('function triples(', 'function renderChart(')+
  section('function validateJournal(', 'function record(')+
  section('function validateBackup(', 'function snapshot(')+
  'return {triples,groupNet,validateBackup,replaceData}'
)(STRATS,validRecord,ledgerKey,favKey);

test('本数字の3個組を順不同で数え、同数は数字順で表示する',()=>{
  const hist=[{n:[31,4,3,2,1],b:6},{n:[31,2,1,6,7],b:3}];
  const top=triples(hist);
  assert.equal(top.length,10);
  assert.deepEqual(top[0],{nums:[1,2,31],count:2});
  assert.deepEqual(top[1],{nums:[1,2,3],count:1});
  assert.equal(triples([hist[0]]).length,10);
});

test('抽せん日で月別・年別の収支を集計し、未確定と日付不明を区別する',()=>{
  const hist=['20251223','20251230','20260106','20260203'].map((d,r)=>({r,d}));
  const rows=[0,500,0,700,null,500].map((paid,r)=>({r,paid,cost:200}));
  assert.deepEqual(groupNet(rows,hist,6),{points:[['202512',100],['202601',-200],['202602',500]],unknown:1});
  assert.deepEqual(groupNet(rows,hist,4).points,[['2025',100],['2026',300]]);
});

test('復元前に3種類すべてのデータを検証し、回号の重複と不正値を拒否する',()=>{
  const row={r:1,cost:600,paid:null};
  const data={format:'miniloto-v1',journal:[{r:1,id:'mix',time:123,lines:[[1,2,3,4,5]]}],
    ledger:[row],favorites:[{pin:[1],ban:[2]}]};
  assert.deepEqual(validateBackup(data),[data.journal,data.ledger,data.favorites]);
  for(const bad of [{format:''},{ledger:[row,row]},{favorites:[{pin:[1],ban:[1]}]},
    {journal:[{...data.journal[0],lines:[[1,1,1,1,1]]}]}]){
    assert.throws(()=>validateBackup({...data,...bad}));
  }
});

test('プレビュー後の変更を保護し、復元途中の容量不足で元に戻す',()=>{
  const map=new Map([['a','old']]);
  const storage={getItem:k=>map.get(k)??null,removeItem:k=>map.delete(k),
    setItem(k,v){if(k==='c')throw Error('quota');map.set(k,v)}};
  const restore=before=>replaceData(storage,['a','b','c'],before,[[],[],[]]);
  assert.throws(()=>restore([null,null,null]),/changed/);
  assert.throws(()=>restore(['old',null,null]),/quota/);
  assert.deepEqual([...map],[['a','old']]);
});

test('期間ごとに全方式の的中率を同じ検証から算出する',()=>{
  const {windows}=finish(evaluate(draws,100,3,1000));
  assert.deepEqual(windows.map(w=>w.n),[100,500,1000]);
  for(const w of windows)assert.equal(w.out.length,6);
  for(const [i,o] of windows[0].out.entries()){
    const hits=windows.map(w=>Math.round(w.out[i].rate*w.n/100));
    assert.ok(hits[0]<=hits[1]&&hits[1]<=hits[2]);
  }
});

const {validDate,sameDraw}=new Function(section('function validDate(', 'const valid=x=>')+
  'return {validDate,sameDraw}')();
test('うるう年、月末、存在しない日付を判別する',()=>{
  assert.ok(validDate('20240229'));
  assert.ok(validDate('20261231'));
  for(const d of ['20260229','20260231','20260431','20260001','20261200','20261301','2026/2/1']){
    assert.equal(validDate(d),false);
  }
});
test('手動結果の日付のみを変更したときも差分を検出する',()=>{
  const x={r:1417,d:'20261215',n:[1,2,3,4,5],b:6};
  assert.ok(sameDraw(x,{...x}));
  assert.equal(sameDraw(x,{...x,d:'20261208'}),false);
});

test('履歴は同じ回の重複口と複数当せんを区別し、結果待ちを分母から除外する',()=>{
  const results=new Map([[1,{n:[1,2,3,4,5],b:6}],[2,{n:[7,8,9,10,11],b:12}]]);
  const entries=[
    {r:1,lines:[[1,2,3,4,5],[1,2,3,4,6]]},
    {r:1,lines:[[5,4,3,2,1],[1,2,3,4,7],[1,2,3,7,8]]},
    {r:2,lines:[[1,2,3,4,5]]},
    {r:3,lines:[[1,2,3,4,5]]},
    {r:3,lines:[[2,3,4,5,6]]}
  ];
  assert.deepEqual(historyStats(entries,results),
    {rounds:2,wins:1,waiting:1,tickets:5,counts:[1,1,1,1]});
  results.delete(1);
  assert.deepEqual(historyStats(entries,results),
    {rounds:1,wins:0,waiting:2,tickets:1,counts:[0,0,0,0]});
});
