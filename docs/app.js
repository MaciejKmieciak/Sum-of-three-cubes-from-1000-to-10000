'use strict';
(() => {
  const {meta,rows}=window.CUBES_DATA;
  const $=id=>document.getElementById(id);
  const fmt=v=>String(v).replace(/\B(?=(\d{3})+(?!\d))/g,',');
  const esc=v=>String(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const statusLabels={solved:'Solved',open:'Unresolved',impossible:'Impossible'};
  let status='solved',highlight=null,matches=[],toastTimer;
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
  const hiddenNoteSources=new Set(['Direct integer search (H ≤ 2,000)','Project archive']);
  function note(r){
    const congruence=fmt(r.n)+' ≡ '+r.mod9+' (mod 9).';
    if(r.status==='impossible')return congruence;
    // Highlight only unresolved targets outside the specialized mod-9 classes.
    const special=r.status==='open'&&r.mod9!==3&&r.mod9!==6;
    const pieces=[special?'<strong class="congruence-unusual">'+congruence+'</strong>':congruence];
    if(r.base!==null){
      pieces.push(fmt(r.n)+' = '+r.factor+'³ × '+link(r.base)+'. '+(rows[r.base-1].status==='solved'?'A solution scales by '+r.factor+'.':'A solution of '+link(r.base)+' would scale by '+r.factor+'.'));
    }
    if(r.scaled_from!==null) pieces.push('Triple scaled from '+link(r.scaled_from)+'.');
    if(r.xyz){
      const abs=x=>x<0n?-x:x;
      const gcd=(a,b)=>{a=abs(a);b=abs(b);while(b){[a,b]=[b,a%b]}return a;};
      let g=r.xyz.map(BigInt).reduce(gcd,0n);
      if(g>1n){
        pieces.push('Nonprimitive (gcd = '+fmt(g)+').');
        if(r.primitive_xyz){
          const triple=r.primitive_xyz.map(fmt).join(', ');
          const credit=r.primitive_url?'<a href="'+esc(r.primitive_url)+'" target="_blank" rel="noopener">'+esc(r.primitive_source)+' ↗</a>':esc(r.primitive_source);
          pieces.push('<strong>Primitive solution:</strong> ('+triple+'). <span class="note-source">'+credit+'</span>');
        }else if(r.primitive_bound){
          pieces.push('No primitive solution through '+fmt(r.primitive_bound)+'.');
        }else pieces.push('No known primitve solutions.');
      }
    }
    if(r.rectangle)pieces.push('<span title="Completed rectangle: D = '+fmt(r.rectangle[0])+', Z = '+fmt(r.rectangle[1])+'">Completed search bound.</span>');
    const src=r.source&&!hiddenNoteSources.has(r.source)?(r.url?'<a href="'+esc(r.url)+'" target="_blank" rel="noopener">'+esc(r.source)+' ↗</a>':esc(r.source)):'';
    return '<span class="note-main">'+pieces.join(' ')+(src?' <span class="note-source">'+src+'</span>':'')+'</span>';
  }

  const showDensity=()=>status!=='impossible';
  function rowHtml(r){
    let values;
    if(r.status==='solved'){
      values=r.xyz.map(v=>'<td class="num">'+fmt(v)+'</td>').join('');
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
    const copy=r.xyz?'<button type="button" class="copy" data-copy="'+r.n+'" aria-label="Copy solution for '+r.n+'" title="Copy exact triple">⧉ Copy</button>':'';
    return '<tr id="n-'+r.n+'"'+(r.n===highlight?' class="highlight"':'')+'><td class="n"><a href="#n-'+r.n+'">'+fmt(r.n)+'</a></td><td>'+badge(r)+'</td>'+values+'<td class="note">'+note(r)+copy+'</td></tr>';
  }
  function limits(value){
    const t=value.trim().replace(/,/g,'').replace(/[–—]/g,'-');
    if(!t)return [1,10000];
    let m=t.match(/^(\d+)(?:\s*-\s*(\d+))?$/);
    if(!m)return null;
    let a=Number(m[1]),b=m[2]?Number(m[2]):a;
    return a<=b?[a,b]:[b,a];
  }
  function render(){
    const search=limits($('search').value);
    matches=search?rows.filter(r=>(status==='all'||r.status===status)&&selectedRanges.has(r.n<=1000?'1-1000':'1001-10000')&&r.n>=search[0]&&r.n<=search[1]):[];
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
        if(a.height===null||b.height===null)return a.height===b.height?a.n-b.n:a.height===null?1:-1;
        const x=BigInt(a.height),y=BigInt(b.height);
        return (x===y?0:x>y?1:-1)*order||a.n-b.n;
      });
    }
    $('rows').innerHTML=matches.length?matches.map(rowHtml).join(''):'<tr><td class="empty" colspan="'+(showDensity()?7:6)+'">'+(!search?'Enter an integer or range, such as 1020 or 1001-2000.':!selectedRanges.size?'Select at least one number range.':'No matching integers. Try another range or filter.')+'</td></tr>';
    const count=fmt(matches.length);
    $('results').textContent=matches.length?'Showing all '+count+' of '+fmt(meta.total)+' integers'+(matches.length===meta.total?'':' (filtered)'):'0 matching integers';
    document.querySelectorAll('.tab').forEach(t=>{const active=t.dataset.status===status;t.classList.toggle('active',active);t.setAttribute('aria-pressed',String(active));});
    document.querySelectorAll('.range-button').forEach(t=>{const active=selectedRanges.has(t.dataset.range);t.classList.toggle('active',active);t.setAttribute('aria-pressed',String(active));});
  }
  function refresh(){highlight=null;render();}
  document.querySelectorAll('.tab').forEach(t=>t.addEventListener('click',()=>{status=t.dataset.status;
    if(!showDensity()&&$('sort').value.startsWith('rho-'))$('sort').value='asc';
    refresh()}));
  $('search').addEventListener('input',refresh);
  document.querySelectorAll('.range-button').forEach(t=>t.addEventListener('click',()=>{
    const range=t.dataset.range;
    if(selectedRanges.has(range))selectedRanges.delete(range);else selectedRanges.add(range);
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
    if(idx<0){status='all';selectedRanges.add('1-1000');selectedRanges.add('1001-10000');$('search').value='';$('sort').value='asc';render();}
    if(highlight!==null){const old=$('n-'+highlight);if(old)old.classList.remove('highlight');}
    highlight=n;
    const row=$('n-'+n);if(row){row.classList.add('highlight');row.scrollIntoView({block:'center',behavior:'auto'});}

  }
  function hash(){const m=location.hash.match(/^#n-(\d+)$/);if(m)jumpTo(+m[1]);}
  window.addEventListener('hashchange',hash);
  document.addEventListener('click',e=>{const anchor=e.target.closest('a[href^="#n-"]');if(anchor&&anchor.hash===location.hash){e.preventDefault();jumpTo(+anchor.hash.slice(3));}});
  function toast(msg){$('toast').textContent=msg;$('toast').classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.remove('visible'),2200);}
  $('rows').addEventListener('click',async e=>{
    const button=e.target.closest('button[data-copy]');if(!button)return;
    const r=rows[+button.dataset.copy-1];
    const equation=r.xyz.map(x=>'('+x+')^3').join(' + ')+' = '+r.n;
    try{await navigator.clipboard.writeText(equation);toast('Exact equation copied.');}
    catch{const box=document.createElement('textarea');box.value=equation;box.style.position='fixed';box.style.opacity='0';document.body.appendChild(box);box.select();const ok=document.execCommand('copy');box.remove();toast(ok?'Exact equation copied.':'Copy unavailable; use the CSV instead.');}
  });
  render();hash();
})();
