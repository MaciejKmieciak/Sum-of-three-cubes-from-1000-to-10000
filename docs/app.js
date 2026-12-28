'use strict';
(() => {
  const {meta,rows}=window.CUBES_DATA;
  const $=id=>document.getElementById(id);
  const fmt=v=>String(v).replace(/\B(?=(\d{3})+(?!\d))/g,',');
  const esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const statusLabels={solved:'Solved',open:'Unresolved',impossible:'Impossible'};
  let status='solved',highlight=null,matches=[];
  const selectedRanges=new Set(['1001-10000']);
  $('snapshot').textContent=meta.snapshot;
  for (const k of Object.keys(statusLabels)){
    $(k+'-count').textContent=fmt(meta.counts[k]);
    $('tab-'+k).textContent=fmt(meta.counts[k]);
  }
  $('tab-all').textContent=fmt(meta.total);
  const percent=100*meta.counts.solved/meta.admissible;
  $('percent').textContent=percent.toFixed(2)+'%';
  $('progress-fill').style.width=percent+'%';
  $('progress').setAttribute('aria-valuenow',percent.toFixed(2));
  $('progress-description').textContent=fmt(meta.counts.solved)+' of '+fmt(meta.admissible)+' admissible targets · '+fmt(meta.projectCount)+' solved in 1,001–10,000';

  const link=n=>'<a href="#n-'+n+'">'+fmt(n)+'</a>';
  const badge=r=>'<span class="status '+r.status+'"><span class="status-dot"></span>'+statusLabels[r.status]+'</span>';
  const project=rows.filter(r=>r.n>1000&&r.status!=='impossible');
  const solved=project.filter(r=>r.xyz);
  $('run-info').textContent=(meta.mode?'Mode '+meta.mode+' · '+fmt(meta.blocks)+' completed segments · ':'')+
    fmt(project.filter(r=>r.stage).length)+' stages in progress or paused · '+fmt(project.filter(r=>r.cone).length)+' inherited V13 cone stages';
  $('goals').innerHTML=[
    ['01','Minimum verified',solved.filter(r=>r.any_minimum).length,solved.length],
    ['02','Primitive known',solved.filter(r=>r.primitive_xyz).length,solved.length],
    ['03','Represented',solved.length,project.length]
  ].map(([id,title,count,total])=>'<article><div><b>'+id+' &nbsp; '+title+'</b><span>'+fmt(total-count)+' left</span></div><strong>'+fmt(count)+' <small>/ '+fmt(total)+'</small></strong><progress aria-label="'+title+'" max="'+total+'" value="'+count+'"></progress></article>').join('');
  function archive(r){
    let out=badge(r);
    if(r.cone)out+='<small class="stage">V13 · cone '+fmt(r.cone)+'</small>';
    if(r.legacy_hit)out+='<small class="stage">V13 discovery · '+(r.any_minimum?'minimum verified':'minimum unverified')+'</small>';
    return out;
  }
  const kinds=new Set(['primitive','nonprimitive']);
  function extraCells(r){
    const special=r.status==='open'&&r.mod9!==3&&r.mod9!==6;
    const mod=fmt(r.n)+' ≡ '+r.mod9+' (mod 9)';
    let kind='',title='';
    if(r.gcd===1){
      kind='Primitive';
      if(r.base)kind+=' (also '+fmt(r.n)+' = '+r.factor+'³ × '+link(r.base)+')';
    }else if(r.gcd>1){
      kind='Nonprimitive: '+r.gcd+'³ × '+link(r.n/(r.gcd**3));
      if(r.primitive_bound)title='No primitive solution through H = '+fmt(r.primitive_bound);
    }
    if(r.gcd===1)title='No primitive solution through '+fmt(r.primitive_bound);
    if(r.xyz)title='No solution through '+fmt(r.bound)+'. '+title;
    if(r.triples){
      const id='triples-'+r.n;
      kind+='<button type="button" class="more-triples" aria-expanded="false" aria-controls="'+id+'">'+r.triples.length+' triples</button>'+
        '<div class="triple-list" id="'+id+'" hidden>'+r.triples.map(t=>'<div>('+t.map(fmt).join(', ')+')</div>').join('')+'</div>';
    }
    const source=r.url&&r.source&&(!r.xyz||BigInt(r.height)>=1000000n)
      ?'<a href="'+esc(r.url)+'" target="_blank" rel="noopener">'+esc(r.source)+'</a>':'';
    return '<td class="modulo'+(special?' congruence-unusual':'')+'">'+mod+'</td>'+
      '<td class="kind" title="'+title+'">'+kind+'</td><td class="credit">'+source+'</td>';
  }

  const showDensity=()=>status!=='impossible';
  const view=()=>$('view').value;
  const bestHeight=r=>view()?r[view()+'_height']:r.height;
  function minimumRow(r){
    const k=view(),base='<tr id="n-'+r.n+'"'+(r.n===highlight?' class="highlight"':'')+'><td class="n">'+link(r.n)+'</td>';
    if(r.status==='impossible')return base+'<td colspan="4">Impossible modulo 9</td></tr>';
    const b=k==='any'?r.bound:r.primitive_bound;
    const label=k==='any'?'No solution through ':'No primitive solution through ';
    const h=bestHeight(r), t=r[k+'_xyz'];
    const gap=r[k+'_minimum']?'<strong class="certified">Verified minimum</strong>':
      (h?fmt(BigInt(b)+1n)+' – '+fmt(BigInt(h)-1n):'From '+fmt(BigInt(b)+1n));
    return base+'<td class="through" title="'+esc(r[k+'_evidence'])+'">'+label+fmt(b)+'</td>'+
      '<td class="num">'+(h?fmt(h):'Unknown')+'</td><td class="interval">'+gap+'</td>'+
      '<td class="triple'+(t&&r.primitive_height!==h?' subdued':'')+'">'+
      (t?'('+t.map(fmt).join(', ')+')':'—')+'</td></tr>';
  }
  function rowHtml(r){
    if(view())return minimumRow(r);
    let values;
    if(r.status==='solved'){
      values=r.xyz.map(v=>'<td class="num'+(r.gcd>1?' subdued':'')+'">'+fmt(v)+'</td>').join('');
    }else{
      const detail=r.status==='impossible'?'No integer solution at any height':r.bound?'No solution through '+fmt(r.bound)+' <span title="No solution with H at most this bound">(H ≤ '+fmt(r.bound)+')</span>':'No known solution; bound unavailable';
      // Show bound once and define it explicitly in the heading/footer.
      const display=r.status==='open'&&r.bound?'No solution through '+fmt(r.bound):detail;
      values='<td colspan="3" class="'+(r.status==='impossible'?'impossible-copy':'no-solution')+'" title="'+esc(detail)+'">'+display+'</td>';
    }
    if(showDensity()){
      values+=r.rho==null?'<td class="dash">—</td>':
        '<td class="num" title="Conjectured solution density ρ(n) ≈ '+r.rho+'">'+r.rho.toFixed(6)+'</td>';
    }
    return '<tr id="n-'+r.n+'"'+(r.n===highlight?' class="highlight"':'')+'><td class="n"><a href="#n-'+r.n+'">'+fmt(r.n)+'</a></td><td>'+archive(r)+'</td>'+values+extraCells(r)+'</tr>';
  }
  function limits(value){
    const t=value.trim().replace(/,/g,'').replace(/[–—]/g,'-');
    if(!t)return [1,10000];
    let m=t.match(/^(\d+)(?:\s*-\s*(\d+))?$/);
    if(!m)return null;
    let a=Number(m[1]),b=m[2]?Number(m[2]):a;
    return a<=b?[a,b]:[b,a];
  }
  const pane=$('table-pane'), slider=$('scroll-position');
  function syncScroll(){
    const max=Math.max(0,pane.scrollWidth-pane.clientWidth);
    $('scroll-strip').hidden=!max;
    slider.max=String(max);
    slider.value=String(Math.round(pane.scrollLeft));
    $('scroll-prev').disabled=pane.scrollLeft<=0;
    $('scroll-next').disabled=pane.scrollLeft>=max-0.5;
  }
  slider.addEventListener('input',()=>{pane.scrollLeft=Number(slider.value);syncScroll();});
  for(const [id,sign] of [['scroll-prev',-1],['scroll-next',1]]){
    $(id).addEventListener('click',()=>{pane.scrollLeft+=sign*pane.clientWidth*.65;syncScroll();});
  }
  pane.addEventListener('scroll',syncScroll,{passive:true});
  window.addEventListener('resize',syncScroll);
  if(typeof ResizeObserver!=='undefined'){
    const observer=new ResizeObserver(syncScroll);
    observer.observe(pane);
    observer.observe($('catalogue-table'));
  }
  $('rows').addEventListener('click',event=>{
    const button=event.target.closest('.more-triples');
    if(!button)return;
    const list=$(button.getAttribute('aria-controls'));
    list.hidden=!list.hidden;
    button.setAttribute('aria-expanded',String(!list.hidden));
    syncScroll();
  });
  function render(){
    const search=limits($('search').value);
    const k=view();
    $('normal-head').hidden=!!k;
    $('minimum-head').hidden=!k;
    $('verification').hidden=!k;
    const showTypes=status==='all'||status==='solved';
    $('types').hidden=!showTypes||!!k;
    const sortControl=$('sort');
    if(!showTypes&&sortControl.value.startsWith('height'))sortControl.value='asc';
    for(const option of sortControl.options){
      if(option.value.startsWith('height'))option.hidden=option.disabled=!showTypes;
    }
    document.querySelectorAll('[data-kind]').forEach(t=>{
      const active=kinds.has(t.dataset.kind);
      t.classList.toggle('active',active);
      t.setAttribute('aria-pressed',String(active));
    });
    matches=search?rows.filter(r=>(status==='all'||r.status===status)&&(k||r.status!=='solved'||kinds.has(r.gcd===1?'primitive':'nonprimitive'))&&selectedRanges.has(r.n<=1000?'1-1000':'1001-10000')&&r.n>=search[0]&&r.n<=search[1]):[];
    if(k){
      if(status==='all')matches=matches.filter(r=>r.status!=='impossible');
      const choice=$('verified').value;
      if(choice)matches=matches.filter(r=>r.status!=='impossible'&&
        (choice==='done'?r[k+'_minimum']:choice==='missing'?!bestHeight(r):bestHeight(r)&&!r[k+'_minimum']));
    }
    $('density-heading').hidden=!showDensity();
    const sort=$('sort').value;
    if(sort==='desc')matches.reverse();
    else if(sort.startsWith('rho-')){
      const direction=sort==='rho-desc'?-1:1;
      matches.sort((a,b)=>{
        if(a.rho==null||b.rho==null)return Number(a.rho==null)-Number(b.rho==null)||a.n-b.n;
        return direction*(a.rho-b.rho)||a.n-b.n;
      });
    }
    else if(sort.startsWith('height')){
      const order=sort.endsWith('desc')?-1:1;
      matches.sort((a,b)=>{
        const ha=bestHeight(a),hb=bestHeight(b);
        if(!ha||!hb)return Number(!ha)-Number(!hb)||a.n-b.n;
        const x=BigInt(ha),y=BigInt(hb);
        return (x===y?0:x>y?1:-1)*order||a.n-b.n;
      });
    }
    $('rows').innerHTML=matches.length?matches.map(rowHtml).join(''):'<tr><td class="empty" colspan="'+(k?5:showDensity()?9:8)+'">'+(!search?'Enter an integer or range, such as 1020 or 1001-2000.':!selectedRanges.size?'Select at least one number range.':'No matching integers. Try another range or filter.')+'</td></tr>';
    syncScroll();
    const count=fmt(matches.length);
    const total=k&&status!=='impossible'?meta.admissible:meta.total;
    $('results').textContent=matches.length?'Showing all '+count+' of '+fmt(total)+' integers'+(matches.length===total?'':' (filtered)'):'0 matching integers';
    document.querySelectorAll('.tab').forEach(t=>{const active=t.dataset.status===status;t.classList.toggle('active',active);t.setAttribute('aria-pressed',String(active));});
    document.querySelectorAll('[data-range]').forEach(t=>{const active=selectedRanges.has(t.dataset.range);t.classList.toggle('active',active);t.setAttribute('aria-pressed',String(active));});
  }
  function refresh(){highlight=null;render();}
  document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>{status=t.dataset.status;
    if(!showDensity()&&$('sort').value.startsWith('rho-'))$('sort').value='asc';
    refresh()}));
  $('view').addEventListener('change',()=>{
    $('verified').value='';
    if(view()){status='all';selectedRanges.add('1-1000');selectedRanges.add('1001-10000');}
    refresh();
  });
  $('verified').addEventListener('change',refresh);
  $('search').addEventListener('input',refresh);
  document.querySelectorAll('[data-range]').forEach(t=>t.addEventListener('click',()=>{
    const range=t.dataset.range;
    if(selectedRanges.has(range))selectedRanges.delete(range);else selectedRanges.add(range);
    refresh();
  }));
  document.querySelectorAll('[data-kind]').forEach(t=>t.addEventListener('click',()=>{
    const kind=t.dataset.kind;
    if(kinds.has(kind))kinds.delete(kind);else kinds.add(kind);
    refresh();
  }));
  $('sort').addEventListener('change',()=>{
    if($('sort').value.startsWith('rho-')&&!showDensity())status='open';
    refresh();
  });
  // Keep the catalogue controls easy to reach even near the last row.
  window.addEventListener('scroll',()=>{$('back-catalogue').hidden=window.scrollY<900;},{passive:true});
  function jumpTo(n){
    if(!Number.isInteger(n)||n<1||n>10000)return;
    const idx=matches.findIndex(r=>r.n===n);
    if(idx<0){$('verified').value='';status=rows[n-1].status==='impossible'?'impossible':'all';kinds.add('primitive');kinds.add('nonprimitive');selectedRanges.add('1-1000');selectedRanges.add('1001-10000');$('search').value='';$('sort').value='asc';render();}
    if(highlight!==null){const old=$('n-'+highlight);if(old)old.classList.remove('highlight');}
    highlight=n;
    const row=$('n-'+n);if(row){row.classList.add('highlight');row.scrollIntoView({block:'center',behavior:'auto'});}

  }
  function hash(){const m=location.hash.match(/^#n-(\d+)$/);if(m)jumpTo(+m[1]);}
  window.addEventListener('hashchange',hash);
  document.addEventListener('click',e=>{const anchor=e.target.closest('a[href^="#n-"]');if(anchor&&anchor.hash===location.hash){e.preventDefault();jumpTo(+anchor.hash.slice(3));}});
  render();hash();
})();
