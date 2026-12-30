'use strict';
const $ = id => document.getElementById(id);
const fmt = x => x == null ? '—' : x.toLocaleString('en-US');
const fixed = x => x == null ? '—' : x.toFixed(5);
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;');
const abs = n => n<0n ? -n : n;
const integers = [], solutions = [];
const {data,credits} = catalogue;
$('date').textContent = catalogue.date;
for(let n=1;n<=10000;n++){
  const [rho,a,ea,p,ep,active,lines] = data[n] || [null,null,null,null,null,false,[]];
  const r={n,mod:n%9,rho:rho?Number(rho):null,a:a?BigInt(a):null,p:p?BigInt(p):null,ea,ep,active,
           status:lines.length?'Solved':rho?'Open':'Impossible',count:lines.length};
  r.items=lines.map(([X,Y,Z,g,b,codes])=>{
    const x=BigInt(X),y=BigInt(Y),z=BigInt(Z),h=abs(x);
    const t={n,x,y,z,g,b,h,codes,mod:n%9,minimum:h===r.a+1n,primitive:g===1&&h===r.p+1n,
             distinct:h!==abs(y)&&abs(y)!==abs(z)};
    solutions.push(t);
    return t;
  });
  const first=r.items[0], prim=r.items.find(t=>t.g===1);
  r.h=first?.h; r.ph=prim?.h; r.minimum=first?.minimum; r.primitive=prim?.primitive;
  const scores=r.items.filter(t=>t.b!=null).map(t=>t.b);
  r.b=scores.length?Math.min(...scores):null;
  integers.push(r);
}
const cubes=new Set(catalogue.minimaOnly);
const ordinary=r=>!cubes.has(r.n);
const targets=integers.filter(r=>r.a!=null&&ordinary(r)), solved=targets.filter(r=>r.count);
const high=targets.filter(r=>r.n>1000);
$('totals').innerHTML=[[solved.length,'Represented'],[targets.length-solved.length,'Open'],
  [integers.length-cubes.size-targets.length,'Impossible'],[targets.reduce((sum,r)=>sum+r.count,0),'Total solutions'],
  [solutions.filter(t=>ordinary(t)&&t.g===1).length,'Primitive solutions'],
  [solutions.filter(t=>ordinary(t)&&t.g>1).length,'Imprimitive solutions']].map(([v,k])=>
  `<div><strong>${fmt(v)}</strong>${k}</div>`).join('');
$('goals').innerHTML=[['Solution known','count'],['Minimum verified','minimum'],['Primitive known','ph'],['Primitive minimum verified','primitive']].map(([title,k])=>{
  const v=high.filter(r=>r[k]).length;
  return `<div>${title}<b>${fmt(v)} / ${fmt(high.length)}</b><progress value="${v}" max="${high.length}"></progress></div>`;
}).join('');
for(let i=0;i<9;i++) $('mod').add(new Option(i,i));

const intCols={n:'n',status:'Status',count:'Triples',h:'Best H',ph:'Primitive H',b:'Lowest B',a:'Excluded through',mod:'Mod 9',rho:'ρ'};
const solCols={n:'n',x:'x',y:'y',z:'z',h:'Height',g:'GCD',b:'Boredom',labels:'Properties',sources:'Sources'};
const size=40;
let mode='int',sort='n',direction=1,page=0,rows=[],expanded=null;
const link=n=>`<a href="#n-${n}">${fmt(n)}</a>`;
const tag=(s,c='')=>`<span class="tag ${c}">${s}</span>`;
const check=(h,ok)=>fmt(h)+(ok?' <b title="Minimum verified">✓</b>':'');
function sources(t){
  return t.codes.map(k=>{
    const [label,url]=credits[k];
    return url?`<a href="${esc(url)}" target="_blank" rel="noopener">${esc(label)}</a>`:esc(label);
  }).join(' · ');
}
function solutionRow(t, nested=false){
  const r=integers[t.n-1];
  let labels=t.g===1?tag('Primitive','blue'):
    'Nonprimitive · '+t.g+'³ × '+link(t.n/t.g**3);
  if(t.primitive) labels+=' '+tag('Primitive minimum verified');
  else if(t.g===1&&t.h===r.ph) labels+=' '+tag('Primitive minimum unverified','amber');
  if(t.minimum) labels+=' '+tag('Overall minimum');
  else if(t.h===r.h) labels+=' '+tag('Overall minimum unverified','amber');
  if(t.b!=null&&t.b===r.b&&r.count>1) labels+=' '+tag('Most balanced','violet');
  if(t.n===3 && t.h>10n**20n) labels+=' '+tag('Booker–Sutherland','amber');
  const src=t.codes.length>1?`<details><summary>${esc(credits[t.codes[0]][0])} +${t.codes.length-1}</summary>${sources(t)}</details>`:sources(t);
  return `<tr class="${t.g>1?'muted':''}">${nested?'':'<td>'+link(t.n)+'</td>'}
    <td>${fmt(t.x)}</td><td>${fmt(t.y)}</td><td>${fmt(t.z)}</td><td>${fmt(t.h)}</td>
    <td>${t.g}</td><td title="${t.b??'Undefined'}">${fixed(t.b)}</td><td>${labels}</td><td>${src}</td></tr>`;
}
function proof(r,primitive){
  const h=primitive?r.ph:r.h, b=primitive?r.p:r.a, evidence=primitive?r.ep:r.ea;
  const title=primitive?'Primitive':'Overall';
  const info=h===b+1n?'Minimum verified at '+fmt(h):'Remaining H from '+fmt(b+1n)+(h?' through '+fmt(h-1n):' upward');
  return `<div><b>${title}</b> · ${info}<br>Excluded through ${fmt(b)} · ${esc(evidence)}</div>`;
}
function detail(r){
  if(r.a==null) return 'Impossible because cubes modulo 9 are 0, 1 or −1.';
  const proofText=`<div class="proof">${proof(r,false)}${proof(r,true)}</div>`;
  const message=r.active?'<p>The equation is verified. V14 is still checking for smaller solutions.</p>':'';
  return `<div class="detail"><a href="#n-${r.n}">n = ${fmt(r.n)} ↗</a> · ${r.count} recorded · ${r.items.filter(t=>t.g===1).length} primitive
    ${message}${proofText}${r.count?`<div class="inner"><table><thead><tr>${Object.values(solCols).slice(1).map(s=>'<th>'+s+'</th>').join('')}</tr></thead>
    <tbody>${r.items.map(t=>solutionRow(t,true)).join('')}</tbody></table></div>`:''}</div>`;
}
function integerRow(r){
  const open=expanded===r.n;
  return `<tr data-n="${r.n}"><td><button aria-expanded="${open}">${open?'−':'+'} &nbsp;${fmt(r.n)}</button></td>
   <td>${tag(r.status,r.status)}${r.active?' '+tag('Search active','amber'):''}</td><td>${r.count}</td>
   <td>${check(r.h,r.minimum)}</td><td>${check(r.ph,r.primitive)}</td><td>${fixed(r.b)}</td>
   <td>${fmt(r.a)}</td><td class="${r.status==='Open'&&![3,6].includes(r.mod)?'rare':''}">${r.mod}</td>
   <td>${r.rho?.toFixed(4)??'—'}</td></tr>`+(open?`<tr><td class="expanded" colspan="9">${detail(r)}</td></tr>`:'');
}
function compare(a,b){
  const x=a[sort],y=b[sort];
  if(x==null||y==null) return Number(x==null)-Number(y==null);
  return direction*(x<y?-1:x>y?1:0)||a.n-b.n;
}
function draw(){
  const columns=mode==='int'?intCols:solCols;
  $('head').innerHTML='<tr>'+Object.entries(columns).map(([k,v])=>{
    const selected=k===sort;
    const label=['labels','sources'].includes(k)?v:`<button data-sort="${k}">${v} ${selected?(direction>0?'↑':'↓'):'↕'}</button>`;
    return `<th aria-sort="${selected?(direction>0?'ascending':'descending'):'none'}">${label}</th>`;
  }).join('')+'</tr>';
  const items=rows.slice(page*size,(page+1)*size);
  $('body').innerHTML=items.map(r=>mode==='int'?integerRow(r):solutionRow(r)).join('')||
    '<tr><td colspan="9">No matches. Try resetting the filters.</td></tr>';
  $('count').textContent=fmt(rows.length)+(mode==='int'?' integers':' solutions');
  $('page').textContent=(page+1)+' / '+fmt(Math.max(1,Math.ceil(rows.length/size)));
  $('prev').disabled=!page;
  $('next').disabled=(page+1)*size>=rows.length;
}
function minimumMatch(row, f){
  if(!f.proof)return true;
  const parent=integers[row.n-1];
  const amongPrimitive=!!f.scope;
  const height=amongPrimitive?parent.ph:parent.h;
  if(height==null)return false;
  // A taller triple is already known to be nonminimal.
  if(mode==='sol' && (row.h!==height || (amongPrimitive && row.g!==1)))return false;
  const verified=amongPrimitive?parent.primitive:parent.minimum;
  return verified===(f.proof==='Verified');
}
function refresh(){
  const overallOnly=mode==='int'?$('known').value==='Only nonprimitive known':$('kind').value==='Nonprimitive';
  const filtering=!!$('proof').value;
  if(!filtering||overallOnly)$('scope').value='';
  $('scopeLabel').hidden=!filtering||overallOnly;
  $('proofHelp').hidden=!filtering;
  const scope=$('scope').value?'among primitive triples':'overall';
  $('proofHelp').textContent='Comparing heights '+scope+'. '+($('proof').value==='Verified'?
    'All smaller heights have been excluded.':'The smallest known height still needs verification.');
  const f=Object.fromEntries([...$('filters').querySelectorAll('input,select')].map(e=>[e.id,e.type==='checkbox'?e.checked:e.value.trim().replaceAll(',','')]));
  $('group').disabled=!!f.find;
  const valid=['lo','hi','find','minH','maxH'].every(k=>/^\d*$/.test(f[k])) &&
    ['minB','maxB'].every(k=>!f[k]||Number.isFinite(Number(f[k])));
  const low=valid&&f.minH?BigInt(f.minH):0n, top=valid&&f.maxH?BigInt(f.maxH):null;
  rows=(mode==='int'?integers:solutions).filter(r=>{
    if(!valid||f.find&&r.n!==+f.find||f.lo&&r.n<+f.lo||f.hi&&r.n>+f.hi||
       f.mod&&r.mod!==+f.mod||f.range==='low'&&r.n>1000||f.range==='high'&&r.n<=1000)return false;
    if(!f.find && (f.group==='cubes' ? ordinary(r) : !ordinary(r)))return false;
    if(!minimumMatch(r,f))return false;
    if(mode==='int'){
      if(f.known==='Known'&&!r.ph)return false;
      if(f.known==='Only nonprimitive known'&&(!r.count||r.ph))return false;
      if(f.status==='Multiple')return r.count>1;
      if(f.status==='Discovery search active')return r.active;
      return !f.status||r.status===f.status;
    }
    if(f.kind&&(f.kind==='Primitive')!==(r.g===1)||r.h<low||top!=null&&r.h>top||
       f.unique&&!r.distinct||(f.finite||f.minB||f.maxB)&&r.b==null||
       f.minB&&r.b<+f.minB||f.maxB&&r.b>+f.maxB)return false;
    return !f.source||r.codes.some(k=>f.source==='Published or public'?credits[k][1]:credits[k][0].startsWith(f.source));
  }).sort(compare);
  page=0;
  expanded=mode==='int'&&f.find&&rows.length===1?rows[0].n:null;
  $('sheet').scrollTo(0,0);
  draw();
}
function switchTo(next,clear=false){
  const keep=clear?'':$('find').value;
  $('filters').reset();
  $('find').value=keep;
  mode=next;sort='n';direction=1;
  $('filters').className=mode;
  $('integers').setAttribute('aria-pressed',mode==='int');
  $('solutions').setAttribute('aria-pressed',mode==='sol');
  $('legend').textContent=mode==='int'?'Select a row to compare triples and search intervals. ✓ means a verified minimum. Best H is the smallest known height. Exclusions apply to all triples.':'Select n for its full record. H is the largest magnitude. Lower boredom means more balanced coordinates. A dash indicates a zero coordinate.';
  refresh();
}
function extra(show){
  $('extra').hidden=!show;
  $('more').textContent=show?'Fewer filters −':'More filters +';
  $('more').setAttribute('aria-expanded',show);
}
function clearLink(){
  if(location.hash.startsWith('#n-')) history.replaceState(null,'','#catalogue');
}
$('filters').onsubmit=e=>e.preventDefault();
$('filters').oninput=()=>{clearLink();refresh()};
$('filters').querySelector('[type=reset]').onclick=e=>{e.preventDefault();clearLink();extra(false);switchTo(mode,true)};
$('more').onclick=()=>extra($('extra').hidden);
$('integers').onclick=()=>switchTo('int');
$('solutions').onclick=()=>switchTo('sol');
$('body').onclick=e=>{
  const tr=e.target.closest('tr[data-n]');
  if(!tr)return;
  const n=+tr.dataset.n;
  expanded=expanded===n?null:n;
  draw();
  const button=$('body').querySelector('[data-n="'+n+'"] button');
  button.focus({preventScroll:true});
  if(expanded)button.scrollIntoView({block:'nearest'});
};
$('head').onclick=e=>{
  const k=e.target.dataset.sort;
  if(!k)return;
  direction=k===sort?-direction:1;sort=k;refresh();
};
function turn(step){page+=step;expanded=null;draw();$('sheet').scrollTop=0;$('count').scrollIntoView({block:'nearest'})}
$('prev').onclick=()=>turn(-1);
$('next').onclick=()=>turn(1);
function jump(){
  const n=Number(location.hash.match(/^#n-(\d+)$/)?.[1]);
  if(!integers[n-1])return;
  switchTo('int',true);
  $('find').value=String(n);refresh();
  $('catalogue').scrollIntoView();
}
window.addEventListener('hashchange',jump);
document.addEventListener('click',e=>{
  const a=e.target.closest('a');
  if(a&&a.hash===location.hash&&a.hash.startsWith('#n-'))jump();
});
const rankings=[
  ['Most recorded triples','int','count',-1,{status:'Multiple'}],
  ['Largest verified minima','int','h',-1,{proof:'Verified'}],
  ['Deepest open searches','int','a',-1,{status:'Open'}],
  ['Most balanced · H ≥ 1,000,000','sol','b',1,{minH:'1000000',finite:true}],
  ['Highest boredom','sol','b',-1,{finite:true}],
  ['Largest primitive triples','sol','h',-1,{kind:'Primitive'}]
];
for(const [title,view,k,d,filters] of rankings){
  const button=document.createElement('button');
  button.textContent=title+' ↗';
  button.onclick=()=>{
    clearLink();switchTo(view,true);extra(!!filters.finite);
    for(const [id,value] of Object.entries(filters))$(id)[value===true?'checked':'value']=value;
    sort=k;direction=d;refresh();$('catalogue').scrollIntoView();
  };
  $('ranks').append(button);
}
switchTo('int');jump();
