/*
  The career page's timeline (#record), shared by cv_template.html and the PDF edition
  (cv_print_template.html): cv_build.py pastes this file into both. The host script defines
  D (the page data), $ (querySelector) and reduce (true for no animation); window.RECORD_W, if
  set, fixes the width the chart is drawn at (the PDF draws it at 1000 and lets it scale).
*/
const DOM=Object.fromEntries(D.domains.map(d=>[d.id,d]));
const MON=['January','February','March','April','May','June','July','August','September','October','November','December'];
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const ts=d=>{const p=d.split('-').map(Number);return Date.UTC(p[0],(p[1]||1)-1,p[2]||1)};
const longD=d=>{const p=d.split('-').map(Number);return (p[2]?p[2]+' ':'')+MON[p[1]-1]+' '+p[0]};
const monD=d=>{const p=d.split('-').map(Number);return MON[p[1]-1]+' '+p[0]};
const mix=(hex,t)=>{const n=parseInt(hex.slice(1),16),r=n>>16,g=n>>8&255,b=n&255,f=v=>Math.round(v*t+255*(1-t));return'#'+[f(r),f(g),f(b)].map(v=>v.toString(16).padStart(2,'0')).join('')};
const STATUS={answered:'Taken up in the reply',partly:'Partly taken up in the reply',none:'Not taken up in the reply',later:'Left to later work in the reply'};
const NOW=D.today;

/* ---------- the record ---------- */
const box=$('#record'),tip=$('#tip');
let pinned=null,lastW=0;
function columns(){
  const cols=[];
  D.reports.forEach(r=>cols.push({kind:'report',it:r,d:r.date,w:5,dots:r.recs.map(q=>({n:q[0],k:q[1],t:q[2],p:q[3]}))}));
  D.letters.filter(l=>l.asks.length).forEach(l=>cols.push({kind:'letter',it:l,d:l.date,w:3,dots:l.asks.map(a=>({n:a[0],k:'a',s:a[1],t:a[2]}))}));
  cols.sort((a,b)=>a.d.localeCompare(b.d));
  return cols;
}
function dodge(items,gap,minX,maxX){
  let cl=items.map(it=>({items:[it]}));
  const place=c=>{const w=c.items.reduce((s,it)=>s+it.cw,0)+gap*(c.items.length-1);const mid=c.items.reduce((s,it)=>s+it.cx,0)/c.items.length;c.w=w;c.x0=Math.max(minX,Math.min(maxX-w,mid-w/2))};
  cl.forEach(place);
  for(let again=true;again;){again=false;
    for(let i=0;i<cl.length-1;i++){const a=cl[i],b=cl[i+1];if(a.x0+a.w+gap>b.x0){const c={items:a.items.concat(b.items)};place(c);cl.splice(i,2,c);again=true;break}}}
  cl.forEach(c=>{let x=c.x0;c.items.forEach(it=>{it.x0=x;x+=it.cw+gap})});
}
function draw(){
  const W=window.RECORD_W||box.clientWidth;if(!W)return;lastW=W;
  if(W<720){drawList();return}
  const L=W>=1000?150:124,R=14,PW=W-L-R,t0=ts(D.from),t1=ts(D.until);
  const X=d=>L+(ts(d)-t0)/(t1-t0)*PW;
  const P=W>=1060?10:W>=900?9:7,RAD=P*.37;
  const cols=columns();
  cols.forEach(c=>{c.cw=c.w*P;c.rows=Math.ceil(c.dots.length/c.w);c.h=c.rows*P;c.cx=X(c.d)});
  dodge(cols,W>=1000?6:4,L,L+PW);
  /* labels sit just above their own column; a label that would collide is raised */
  const LH=15,placed=[];
  cols.filter(c=>c.kind==='report').forEach(c=>{
    const lw=c.it.short.length*7.1+8,mid=Math.max(L+lw/2,Math.min(L+PW-lw/2,c.x0+c.cw/2));
    let ly=-c.h-9;
    const clash=()=>placed.some(p=>mid-lw/2<p.b+4&&mid+lw/2>p.a-4&&Math.abs(p.y-ly)<LH)||cols.some(o=>o!==c&&mid-lw/2<o.x0+o.cw&&mid+lw/2>o.x0&&ly>-o.h-13);
    while(clash())ly-=LH;
    placed.push({a:mid-lw/2,b:mid+lw/2,y:ly});c.lx=mid;c.ly=ly;
  });
  const minY=Math.min(...placed.map(p=>p.y),...cols.map(c=>-c.h))-14;
  const base=-minY+4,axisY=base+9;
  const lanes=[{k:'inq',label:'Inquiries',h:34},{k:'let',label:'Letters',h:30},{k:'ses',label:'One-off sessions',sub:'ministers and leaders',h:34},{k:'deb',label:'Lords debates',sub:'open in Hansard',h:34}];
  let y=axisY+38;lanes.forEach(l=>{l.y=y;y+=l.h});
  const H=y+4;
  let s=`<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" class="${reduce?'':'pre'}" aria-hidden="true">`;
  /* year grid and axis */
  s+='<g class="ax">';
  for(let yr=2022;yr<=2027;yr++){const x=X(yr+'-01-01');s+=`<line x1="${x}" x2="${x}" y1="4" y2="${H-4}" stroke="#DCE1E8"/>`+(x+40<=W?`<text class="yr" x="${x+5}" y="${axisY+19}">${yr}</text>`:'')}
  s+=`<text x="${X(D.from)}" y="${axisY+19}">June 2021</text>`;
  s+=`<line x1="${L}" x2="${L+PW}" y1="${axisY}" y2="${axisY}" stroke="#121B2E" stroke-width="1.5"/></g>`;
  const nx=X(NOW);
  s+=`<line class="now" x1="${nx}" x2="${nx}" y1="${axisY+6}" y2="${H-4}"/><text class="nowl" x="${nx-5}" y="${H-8}" text-anchor="end">Today</text>`;
  /* lanes */
  lanes.forEach(l=>{s+=`<text class="ln-label" x="0" y="${l.y+4}">${l.label}</text>`+(l.sub?`<text class="ln-sub" x="0" y="${l.y+19}">${l.sub}</text>`:'')});
  /* columns */
  cols.forEach((c,ci)=>{
    const col=DOM[c.it.domain].color,pale=mix(col,.36);
    const lab=c.kind==='report'?`${c.it.title}, ${monD(c.d)}: ${c.dots.length} conclusions and recommendations`:`Letter on ${c.it.short}, ${monD(c.d)}: ${c.dots.length} asks`;
    s+=`<g class="col" data-col="${ci}" tabindex="0" role="button" aria-label="${esc(lab)}">`;
    s+=`<rect class="hit" x="${c.x0-2}" y="${base-c.h-4}" width="${c.cw+4}" height="${c.h+6}" rx="3"/>`;
    const mx=c.x0+c.cw/2;
    s+=Math.abs(mx-c.cx)>2?`<path class="lead2" d="M${mx} ${base+1} V${base+4.5} H${c.cx} V${axisY}" fill="none"/>`:'';
    s+=`<line x1="${c.cx}" x2="${c.cx}" y1="${axisY-4}" y2="${axisY+4}" stroke="${col}" stroke-width="2"/>`;
    c.dots.forEach((q,i)=>{
      const cx=c.x0+(i%c.w+.5)*P,cy=base-(Math.floor(i/c.w)+.5)*P,dl=reduce?0:Math.min(1600,ci*70+i*6);
      if(q.k==='a')s+=`<circle class="dot" data-i="${i}" cx="${cx}" cy="${cy}" r="${RAD-.5}" fill="#fff" stroke="${col}" stroke-width="1.4" style="transition-delay:${dl}ms"/>`;
      else s+=`<circle class="dot" data-i="${i}" cx="${cx}" cy="${cy}" r="${RAD}" fill="${q.k==='r'?col:pale}" style="transition-delay:${dl}ms"/>`;
    });
    if(c.kind==='report')s+=`<text class="cl" x="${c.lx}" y="${base+c.ly}" text-anchor="middle">${esc(c.it.short)}</text>`;
    s+='</g>';
  });
  /* inquiries: two sub-rows */
  const inq=D.inquiries.map(q=>({...q,x1:X(q.start),x2:X(q.end)}));const ends=[];
  inq.forEach(q=>{let r=0;while(ends[r]!==undefined&&ends[r]>q.x1-2)r++;ends[r]=q.x2;q.r=r});
  const li=lanes[0];
  inq.forEach((q,i)=>{s+=`<g class="lane" data-k="inq" data-i="${i}"><rect x="${q.x1}" y="${li.y-8+q.r*11}" width="${Math.max(3,q.x2-q.x1)}" height="8" rx="2" fill="${DOM[q.domain].color}" opacity=".85"/><rect class="hit" x="${q.x1}" y="${li.y-11+q.r*11}" width="${Math.max(8,q.x2-q.x1)}" height="13"/></g>`});
  /* letters */
  const ll=lanes[1];const lx=[];
  D.letters.forEach((l,i)=>{let x=X(l.date),off=0;while(lx.some(v=>Math.abs(v[0]-x)<9&&v[1]===off))off+=1;lx.push([x,off]);
    s+=`<g class="lane" data-k="let" data-i="${i}"><rect x="${x-4.5}" y="${ll.y-9-off*11}" width="9" height="9" rx="1" fill="${DOM[l.domain].color}"/><rect class="hit" x="${x-7}" y="${ll.y-12-off*11}" width="14" height="15"/></g>`});
  /* sessions */
  const sl=lanes[2];const sx=[];
  D.sessions.forEach((q,i)=>{let x=X(q.d),off=0;while(sx.some(v=>Math.abs(v[0]-x)<10&&v[1]===off))off+=1;sx.push([x,off]);
    s+=`<g class="lane" data-k="ses" data-i="${i}"><circle cx="${x}" cy="${sl.y-4-off*11}" r="4.6" fill="${DOM[q.domain].color}" stroke="#fff" stroke-width="1.5"/><rect class="hit" x="${x-8}" y="${sl.y-12-off*11}" width="16" height="16"/></g>`});
  /* debates, each a link to the debate in Hansard */
  const dl=lanes[3];
  D.reports.forEach((r,i)=>{if(!r.debate)return;const x=X(r.debate.d),yy=dl.y-2,sch=r.debate.scheduled;
    const shape=`<path d="M${x} ${yy-7} L${x+7} ${yy} L${x} ${yy+7} L${x-7} ${yy}Z" fill="${sch?'#fff':DOM[r.domain].color}" stroke="${sch?DOM[r.domain].color:'#fff'}" stroke-width="1.6"/><rect class="hit" x="${x-10}" y="${yy-11}" width="20" height="22"/>`;
    s+=r.debate.url&&!sch?`<a class="lane" data-k="deb" data-i="${i}" href="${esc(r.debate.url)}" tabindex="-1">${shape}</a>`:`<g class="lane" data-k="deb" data-i="${i}">${shape}</g>`});
  s+='</svg>';
  const old=box.querySelector('svg');if(old)old.remove();
  box.insertAdjacentHTML('afterbegin',s);
  const svg=box.querySelector('svg');
  wire(svg,cols);
  if(!reduce&&!box.dataset.shown){const io=new IntersectionObserver(es=>{if(es.some(e=>e.isIntersecting)){box.dataset.shown=1;requestAnimationFrame(()=>svg.classList.remove('pre'));io.disconnect()}},{threshold:.25});io.observe(box)}
  else svg.classList.remove('pre');
}
function tipHTML(kind,o,c){
  if(kind==='dot'){const r=c.it;
    if(c.kind==='report')return `<b>${o.k==='r'?'Recommendation':'Conclusion'} ${o.n}</b><span class="m">${esc(r.short)}, ${monD(r.date)}${o.p?`, paragraph ${o.p}`:''}</span><span class="t">${esc(o.t)}</span><a href="${esc(r.explore)}#r=${o.n}">Read it in the explorer</a>`;
    return `<b>Ask ${o.n}</b><span class="m">Letter on ${esc(r.short)}, ${longD(r.date)}</span><span class="t">${esc(o.t)}</span>${STATUS[o.s]?`<span class="s">${STATUS[o.s]}</span>`:''}${r.viz?`<a href="${esc(r.viz)}">Visualise the letter</a>`:''}`}
  if(kind==='col'){const r=c.it;
    if(c.kind==='report'){const nc=r.recs.filter(q=>q[1]==='c').length;return `<b>${esc(r.title)}</b><span class="m">${esc(r.paper)}, published ${longD(r.date)}</span><span class="t">${r.recs.length} conclusions and recommendations, ${r.recs.length-nc} of them recommendations. ${r.oral} evidence sessions and ${r.written} written submissions.</span><a href="${esc(r.deck)}">Visualise the report</a><a href="#r-${esc(r.id)}">Read about it below</a>`}
    return `<b>Letter: ${esc(r.title)}</b><span class="m">${longD(r.date)}, to ${esc(r.to)}</span><span class="t">${c.dots.length} asks.${r.reply?` Reply ${longD(r.reply.d)}.`:''}</span>${r.viz?`<a href="${esc(r.viz)}">Visualise the letter</a>`:`<a href="${esc(r.url)}">The letter (PDF)</a>`}`}
  if(kind==='inq')return `<b>Inquiry: ${esc(o.short)}</b><span class="m">${longD(o.start)} to ${longD(o.end)}</span><span class="t">${o.report?'Ended in the report.':'Ended in a letter to the minister.'}</span>${o.report?`<a href="#r-${esc(o.report)}">Read about the report</a>`:''}`;
  if(kind==='let')return `<b>Letter: ${esc(o.title)}</b><span class="m">${longD(o.date)}, to ${esc(o.to)}</span>${o.reply?`<span class="t">Reply ${longD(o.reply.d)}${o.reply.from?', from '+esc(o.reply.from):''}.</span>`:'<span class="t">No published reply.</span>'}${o.viz?`<a href="${esc(o.viz)}">Visualise the letter</a>`:`<a href="${esc(o.url)}">The letter (PDF)</a>`}`;
  if(kind==='ses')return `<b>${esc(o.who||o.topic)}</b><span class="m">${esc(o.role||'Single-subject session')}, ${longD(o.d)}</span>${o.with?`<span class="t">${esc(o.with)}</span>`:''}${o.url?`<a href="${esc(o.url)}">The transcript</a>`:''}`;
  if(kind==='deb'){const d=o.debate;return `<b>Lords debate: ${esc(o.short)}</b><span class="m">${d.scheduled?'Scheduled for ':''}${longD(d.d)}</span>${d.url&&!d.scheduled?'<span class="t">Choose the diamond to read the debate in Hansard.</span>':''}`}
  return '';
}
function showTip(html,x,y,pin){
  tip.innerHTML=html+(pin?'<button class="x" type="button" aria-label="Close">×</button>':'');
  tip.classList.add('show');tip.classList.toggle('pin',!!pin);
  const bw=box.clientWidth,tw=tip.offsetWidth,th=tip.offsetHeight;
  let left=x+14,top=y-th-12;if(left+tw>bw)left=Math.max(0,x-tw-14);if(top<0)top=y+16;
  tip.style.left=left+'px';tip.style.top=top+'px';
  if(pin){const b=tip.querySelector('.x');b.onclick=()=>hideTip(true)}
}
function hideTip(force){if(pinned&&!force)return;pinned=null;tip.classList.remove('show','pin');const svg=box.querySelector('svg');if(svg){svg.classList.remove('hov');svg.querySelectorAll('.on').forEach(e=>e.classList.remove('on'))}}
function wire(svg,cols){
  const at=(e)=>{const b=box.getBoundingClientRect();return[e.clientX-b.left,e.clientY-b.top]};
  const target=e=>{
    const dot=e.target.closest('.dot'),col=e.target.closest('.col'),lane=e.target.closest('.lane');
    if(col){const c=cols[+col.dataset.col];if(dot)return{kind:'dot',o:c.dots[+dot.dataset.i],c,el:col};return{kind:'col',c,el:col}}
    if(lane){const k=lane.dataset.k,i=+lane.dataset.i;const o=k==='inq'?D.inquiries[i]:k==='let'?D.letters[i]:k==='ses'?D.sessions[i]:D.reports[i];return{kind:k,o,el:lane}}
    return null};
  const focus=t=>{svg.classList.add('hov');svg.querySelectorAll('.on').forEach(e=>e.classList.remove('on'));t.el.classList.add('on')};
  let curDot=null;const mark=el=>{if(curDot&&curDot!==el)curDot.classList.remove('cur');curDot=el;if(el)el.classList.add('cur')};
  svg.addEventListener('pointermove',e=>{if(pinned||e.pointerType==='touch')return;const t=target(e);if(!t){mark(null);hideTip();return}focus(t);mark(t.kind==='dot'?e.target.closest('.dot'):null);const[x,y]=at(e);showTip(tipHTML(t.kind,t.o,t.c),x,y,false)});
  svg.addEventListener('pointerleave',()=>{if(!pinned)mark(null);hideTip()});
  svg.addEventListener('click',e=>{const t=target(e);if(!t){hideTip(true);return}
    if(t.kind==='deb'&&t.el.tagName.toLowerCase()==='a'){hideTip(true);return}
    if(t.kind==='col'&&t.c.kind==='report'&&e.pointerType!=='touch'){hideTip(true);location.hash='r-'+t.c.it.id;return}
    focus(t);const[x,y]=at(e);pinned=t;showTip(tipHTML(t.kind,t.o,t.c),x,y,true)});
  svg.querySelectorAll('.col').forEach(g=>{
    g.addEventListener('focus',()=>{const c=cols[+g.dataset.col];const r=g.getBoundingClientRect(),b=box.getBoundingClientRect();focus({el:g});showTip(tipHTML('col',null,c),r.left-b.left+r.width/2,r.top-b.top,false)});
    g.addEventListener('blur',()=>hideTip(true));
    g.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();const c=cols[+g.dataset.col];if(c.kind==='report')location.hash='r-'+c.it.id;else location.href=c.it.viz||c.it.url}});
  });
}
addEventListener('keydown',e=>{if(e.key==='Escape')hideTip(true)});
document.addEventListener('click',e=>{if(pinned&&!box.contains(e.target))hideTip(true)});

/* the record as a list, for narrow screens */
function drawList(){
  const el=$('#recordList');if(el.dataset.done)return;el.dataset.done=1;
  const items=[];
  D.reports.forEach(r=>items.push({d:r.date,html:`<div class="ri" style="--c:${DOM[r.domain].color}"><span class="d">${longD(r.date)}, report</span><a href="#r-${esc(r.id)}"><b>${esc(r.short)}</b></a>: ${r.recs.length} conclusions and recommendations <a class="v" href="${esc(r.deck)}">Visualise</a><span class="dots">${r.recs.map(q=>`<i class="${q[1]==='c'?'c':''}"></i>`).join('')}</span></div>`}));
  D.letters.forEach(l=>items.push({d:l.date,html:`<div class="ri${l.asks.length?'':' small'}" style="--c:${DOM[l.domain].color}"><span class="d">${longD(l.date)}, letter</span><b>${esc(l.short)}</b>${l.asks.length?`: ${l.asks.length} asks`:''}${l.viz?` <a class="v" href="${esc(l.viz)}">Visualise</a>`:''}${l.asks.length?`<span class="dots">${l.asks.map(()=>'<i class="a"></i>').join('')}</span>`:''}</div>`}));
  const years={};
  D.sessions.forEach(q=>{const y=q.d.slice(0,4);(years[y]=years[y]||[]).push(q)});
  Object.entries(years).forEach(([y,qs])=>items.push({d:y+'-12-31',html:`<div class="ri small"><span class="d">${y}</span>${qs.length} one-off session${qs.length>1?'s':''}: ${qs.map(q=>esc(q.who||q.topic)).join('; ')}</div>`}));
  D.reports.forEach(r=>{if(r.debate&&!r.debate.scheduled)items.push({d:r.debate.d,html:`<div class="ri small"><span class="d">${longD(r.debate.d)}, Lords debate</span>${r.debate.url?`<a href="${esc(r.debate.url)}">${esc(r.short)}, in Hansard</a>`:esc(r.short)}</div>`})});
  items.sort((a,b)=>a.d.localeCompare(b.d));
  let out='',cur='';
  items.forEach(it=>{const y=it.d.slice(0,4);if(y!==cur){if(cur)out+='</div>';out+=`<div class="yr-block"><h3>${y}</h3>`;cur=y}out+=it.html});
  el.innerHTML=out+'</div>';
  $('#hint').hidden=true;
}

draw();
let rt;addEventListener('resize',()=>{clearTimeout(rt);rt=setTimeout(()=>{if(Math.abs(box.clientWidth-lastW)>2){hideTip(true);draw()}},150)});
