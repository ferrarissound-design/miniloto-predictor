#!/usr/bin/env python3
"""claude.ai版 src/miniloto-original.html から GitHub Pages 用の index.html を作る（移行用・一度きり）。

予想ロジック（stats/weights/gen/backtest）・デザイン・文言はそのまま残し、
claude.ai 専用部分（claude.use / DB / meta / dbDraws）と埋め込みデータ RAW だけを置き換える。
各置換は「元の文字列がちょうど1回出てくる」ことを確認してから行う。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / "src" / "miniloto-original.html").read_text(encoding="utf-8")
html = src


def rep(old: str, new: str) -> None:
    global html
    c = html.count(old)
    if c != 1:
        raise SystemExit(f"置換対象が{c}回見つかった（1回であるべき）:\n{old[:120]}")
    html = html.replace(old, new)


# --- head: PWA / iPhone ホーム画面用 ---
rep('<title>ミニロト予想マシン</title>\n',
    '<title>ミニロト予想マシン</title>\n'
    '<meta name="theme-color" content="#c8102e">\n'
    '<meta name="description" content="過去の当せん番号の出目で遊ぶミニロト予想マシン">\n'
    '<link rel="manifest" href="manifest.webmanifest">\n'
    '<link rel="icon" href="icons/icon-192.png" type="image/png">\n'
    '<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">\n'
    '<meta name="apple-mobile-web-app-capable" content="yes">\n'
    '<meta name="mobile-web-app-capable" content="yes">\n'
    '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">\n'
    '<meta name="apple-mobile-web-app-title" content="ミニロト予想">\n')

# --- 手動データの書き出し・読み込み UI（既存のクラスだけで組む）と、読み込み中表示用の小さなCSS ---
rep('@media(max-width:820px){.imp{grid-template-columns:minmax(0,1fr)}}\n',
    '@media(max-width:820px){.imp{grid-template-columns:minmax(0,1fr)}}\n'
    '.mv{margin-top:18px;padding-top:14px;border-top:1px solid var(--line)}.mv h3{font-size:15px}\n'
    '.boot{font-size:15px;opacity:.9;padding:12px 0}\n'
    # 元のHTMLでは .scroll にルールがなく、390px幅で履歴表の「取り込み/削除」列が切れていた
    '.scroll{overflow-x:auto}\n')

# 起動直後（データ読み込み前）に ResizeObserver が drawSum を呼ぶと NaN になるので、データがある時だけ描く
rep("const sumObs=new ResizeObserver(()=>drawSum());",
    "const sumObs=new ResizeObserver(()=>{if(draws.length)drawSum()});")
rep('    <div class="pv" id="pv"></div>\n   </div>\n',
    '    <div class="pv" id="pv"></div>\n'
    '    <div class="mv">\n'
    '     <h3>手動データの引っ越し</h3>\n'
    '     <p>この端末で手動追加した結果を、別の端末に移せる。書き出すとクリップボードにコピーされるので、移したい端末で下に貼り付けて読み込んでね。</p>\n'
    '     <div class="small"><button class="btn sub" id="exp" type="button">手動データを書き出す（コピー）</button><span id="emsg"></span></div>\n'
    '     <textarea id="imp" placeholder="書き出した手動データをここに貼り付け" style="margin-top:8px"></textarea>\n'
    '     <div class="small" style="margin-top:8px"><button class="btn sub" id="impBtn" type="button">読み込む（貼り付け）</button><span id="imsg"></span></div>\n'
    '    </div>\n'
    '   </div>\n')

# --- データ: RAW を消して data/draws.json を fetch する ---
html, k = re.subn(r'const RAW="[^"]*";?\n', '', html)
if k != 1:
    raise SystemExit("RAW の削除に失敗")
rep("const base=RAW.split(';').map(s=>{const a=s.split(',').map(Number);return{r:a[0],d:String(a[1]),n:a.slice(2,7).sort((x,y)=>x-y),b:a[7]}});\n",
    "let base=[];\n")
rep("let dbDraws=[],DB=null,canWrite=null,meta=null,dbState='none';\n",
    "let meta=null,dataState='loading',fromCache=false;\n"
    "const BASE_LAST=1415;// 第1415回までは claude.ai 版からの移行データ。これより後は GitHub Actions が自動で追加した回\n")
# 手動データは JSON の同じ回より優先しない（JSON 側が正）
rep("const merge=()=>{const m=new Map();base.forEach(x=>m.set(x.r,x));dbDraws.forEach(x=>m.set(x.r,x));extra.forEach(x=>{if(!m.has(x.r)||m.get(x.r).src!=='auto')m.set(x.r,x)});draws=[...m.values()].sort((a,b)=>a.r-b.r)};\nmerge();\n",
    "const merge=()=>{const m=new Map();base.forEach(x=>m.set(x.r,x));extra.forEach(x=>{if(!m.has(x.r))m.set(x.r,x)});draws=[...m.values()].sort((a,b)=>a.r-b.r)};\n"
    "const saveExtra=()=>{try{localStorage.setItem('ml-extra',JSON.stringify(extra))}catch(e){}};\n")

# --- 履歴の「削除」: 手動（この端末）分だけ ---
rep("${(x.src==='local'||(x.src==='manual'&&canWrite!==false))?` <button class=\"del\" data-r=\"${x.r}\" data-s=\"${x.src}\">削除</button>`:''}",
    "${x.src==='local'?` <button class=\"del\" data-r=\"${x.r}\" data-s=\"${x.src}\">削除</button>`:''}")

# --- 自動の表示: data/draws.json と data/meta.json から作る ---
rep("""
 let a,b,c='';
 if(dbState==='none'){a='自動取り込みは、このページをclaude.aiで開いたときに動くよ';b='今は手動で追加した結果だけ使える（この端末に保存）。'}
 else if(dbState==='error'){a='自動取り込みのデータを読めなかった';b='手動の追加はこの端末に保存される。時間をおいて開き直してみて。'}
 else if(dbState==='loading'){a='自動取り込みのデータを確認中…';b=''}
 else{
  a=late?`第${L.r+1}回（${nd.getMonth()+1}/${nd.getDate()}）の結果はまだ入ってない`:`最新の第${L.r}回まで取り込み済み`;c=late?'wait':'ok';
  b=`毎週水曜の朝7:40ごろ、Claudeが当せん番号を調べて自動で追加する。`+(meta&&meta.checkedAt?`最終チェック ${fmtT(meta.checkedAt)}${meta.note?'：'+String(meta.note).slice(0,80):''}`:'まだ自動チェックの記録はない。')+(late?' 急ぐなら右の貼り付けで追加できるよ。':'');
 }
""", """
 let a,b,c='';
 const J=base[base.length-1];
 a=late?`第${L.r+1}回（${nd.getMonth()+1}/${nd.getDate()}）の結果はまだ入ってない`:`最新の第${L.r}回まで取り込み済み`;c=late?'wait':'ok';
 b=`毎週水曜の朝、GitHub Actionsが当せん番号を取得して自動で更新する。データの最新は第${J.r}回`+(meta&&meta.updatedAt?`（最終更新 ${fmtT(meta.updatedAt)}${meta.note?'：'+String(meta.note).slice(0,80):''}）。`:'。')+(fromCache?' 今は通信できないので、前に保存したデータで表示してる。':'')+(late?' 急ぐなら右の貼り付けで追加できるよ。':'');
""")
# renderSync の L,nd はマージ後の最新（手動含む）を使う＝元のロジックのまま

# --- 手動追加: localStorage のみ ---
rep("""async function addDraws(list,src){
 let saved=0,localN=0;
 for(const x of list){
  if(DB&&canWrite!==false){try{await DB.collection('draws').doc('r'+x.r).set({r:x.r,d:x.d,n:x.n,b:x.b,src:'manual',at:new Date().toISOString()});saved++;continue}catch(e){if(e&&e.code==='invalid_argument')canWrite=false}}
  extra=extra.filter(y=>y.r!==x.r).concat({...x,src:'local'});localN++;
 }
 if(localN){try{localStorage.setItem('ml-extra',JSON.stringify(extra))}catch(e){}}
 refreshAll();
 return localN?`${saved+localN}回分を追加した（${localN}回分はこの端末だけに保存）。`:`${saved}回分を追加した。ほかの端末で開いても反映される。`;
}""", """const inBase=r=>base.some(y=>y.r===r);
async function addDraws(list,src){
 let localN=0;
 for(const x of list){
  if(inBase(x.r))continue;
  extra=extra.filter(y=>y.r!==x.r).concat({...x,src:'local'});localN++;
 }
 if(localN)saveExtra();
 refreshAll();
 return localN?`${localN}回分を追加した（この端末だけに保存）。`:'公式データに入っている回だけだったので、追加するものはなかった。';
}""")
rep("""  if(d.dataset.s==='manual'&&DB){DB.doc('draws/r'+r).delete().catch(()=>{$('msg').textContent='削除できなかった。'})}
  else{extra=extra.filter(x=>x.r!==r);try{localStorage.setItem('ml-extra',JSON.stringify(extra))}catch(err){}refreshAll()}return}""",
    """  extra=extra.filter(x=>x.r!==r);saveExtra();refreshAll();return}""")
# 貼り付けプレビュー：JSON に入っている回は「公式データあり」と出して追加対象から外す
rep("""${h?(same?'<span class="src">登録済み・同じ</span>':'<span class="src" style="background:var(--yel);color:#1d1014">登録済みと違う→上書き</span>'):''}""",
    """${h?(same?'<span class="src">登録済み・同じ</span>':inBase(x.r)?'<span class="src">公式データあり→追加しない</span>':'<span class="src" style="background:var(--yel);color:#1d1014">登録済みと違う→上書き</span>'):''}""")
rep(""" if(!valid(x)){$('msg').textContent='回・抽せん日を入れて、本数字5個とボーナスは1〜31の全部ちがう数字にしてね。';return}\n""",
    """ if(!valid(x)){$('msg').textContent='回・抽せん日を入れて、本数字5個とボーナスは1〜31の全部ちがう数字にしてね。';return}\n"""
    """ if(inBase(x.r)){$('msg').textContent=`第${x.r}回はもう公式データに入ってるので、追加しなくて大丈夫。`;return}\n""")

# --- 起動: data/draws.json と meta.json を読む。失敗したら SW のキャッシュ、だめならエラー表示 ---
rep("""function refreshAll(){merge();sumRange();renderTop();renderGrid();renderOE();renderHist();draw()}
refreshAll();
(async()=>{
 if(!(window.claude&&claude.use))return;
 dbState='loading';renderSync();
 try{DB=await claude.use('db')}catch(e){DB=null}
 if(!DB){dbState='none';renderSync();return}
 try{const U=await claude.use('user');if(U&&U.isOwner){const o=await U.isOwner();if(o===false)canWrite=false;else if(o)canWrite=true}}catch(e){}
 const tm=setTimeout(()=>{if(dbState==='loading'){dbState='error';renderSync()}},10000);
 const unsubDraws=DB.collection('draws').onSnapshot(sn=>{clearTimeout(tm);dbState='ok';dbDraws=sn.docs.map(d=>norm(d.data(),'auto')).filter(Boolean);refreshAll()},()=>{clearTimeout(tm);dbState='error';renderSync()});
 const unsubMeta=DB.doc('meta/sync').onSnapshot(sn=>{meta=sn.exists?sn.data():null;renderSync()},()=>{});
})();""", """function refreshAll(){if(dataState!=='ok')return;merge();sumRange();renderTop();renderGrid();renderOE();renderHist();draw()}

// ---- 手動データの書き出し・読み込み ----
$('exp').addEventListener('click',async()=>{
 const t=JSON.stringify(extra.map(({r,d,n,b})=>({r,d,n,b})));
 if(!extra.length){$('emsg').textContent='この端末には手動で追加した結果がない。';return}
 try{await navigator.clipboard.writeText(t);$('emsg').textContent=`${extra.length}回分をコピーした。`}
 catch(err){$('imp').value=t;$('emsg').textContent='コピーできなかったので、下の欄に出した。全部選択してコピーしてね。'}
});
$('impBtn').addEventListener('click',()=>{
 const t=$('imp').value.trim();if(!t){$('imsg').textContent='貼り付け欄が空っぽ。';return}
 let list=null;try{const j=JSON.parse(t);if(Array.isArray(j))list=j.map(o=>norm(o,'local')).filter(Boolean)}catch(err){}
 if(!list)list=parsePaste(t);
 if(!list.length){$('imsg').textContent='読み取れなかった。書き出したデータをそのまま貼ってね。';return}
 const skip=list.filter(x=>inBase(x.r)).length;
 addDraws(list).then(()=>{$('imp').value='';$('imsg').textContent=`${list.length-skip}回分を読み込んだ。`+(skip?`（${skip}回分は公式データに入っているので使わない）`:'')});
});

// ---- 起動 ----
function bootMsg(t,retry){$('lines').innerHTML=`<p class="boot">${t}</p>`+(retry?'<button class="ghost" id="reload" type="button">もう一度読み込む</button>':'');$('sync1').textContent=t;$('sync2').textContent='';if(retry)$('reload').addEventListener('click',boot)}
async function getJSON(url){
 try{const r=await fetch(url,{cache:'no-cache'});if(!r.ok)throw new Error(r.status);return{j:await r.json(),cached:r.headers.get('x-sw-cache')==='1'}}
 catch(err){if('caches' in window){const c=await caches.match(url,{ignoreSearch:true});if(c)return{j:await c.json(),cached:true}}throw err}
}
async function boot(){
 dataState='loading';bootMsg('当せん番号データを読み込み中…');
 try{
  const D=await getJSON('data/draws.json');
  const list=(Array.isArray(D.j)?D.j:[]).map(o=>norm(o,'json')).filter(Boolean).map(x=>{const y={r:x.r,d:x.d,n:x.n,b:x.b};if(x.r>BASE_LAST)y.src='auto';return y});
  if(!list.length)throw new Error('empty');
  base=list.sort((a,b)=>a.r-b.r);fromCache=D.cached;
  try{meta=(await getJSON('data/meta.json')).j}catch(err){meta=null}
 }catch(err){dataState='error';bootMsg('当せん番号データを読み込めなかった。電波のいいところで、もう一度読み込んでみて。',true);return}
 // JSON に入った回は JSON 側を正とする：同じ回の手動データは消す
 const n0=extra.length;extra=extra.filter(x=>!inBase(x.r));if(extra.length!==n0)saveExtra();
 dataState='ok';refreshAll();
}
boot();
if('serviceWorker' in navigator&&location.protocol!=='file:')addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}));""")

# 書き出し・読み込みで使う fmtT は renderSync 内のまま。sync 表示の「自動」以外の文言は変更なし。
assert "claude." not in html.replace("claude.ai", ""), "claude.use が残っている"
for w in ("dbDraws", "DB.", "dbState", "canWrite", "RAW"):
    assert w not in html, f"{w} が残っている"

(ROOT / "index.html").write_text(html, encoding="utf-8")
print("index.html を書き出した", len(html), "bytes")
