/* The news desk: the right-hand panel every app on this site shares.
   Desk.mount(element, {src, theme, go, maps}) draws the findings a collector/desk_*.py script wrote.
   go(finding) shows a finding in the app. maps(chart) may return a node for charts only that app can draw.
   Charts are drawn when they scroll into view and dropped when they leave. */
const Desk=(()=>{
 const H='http://www.w3.org/2000/svg',W=316,el=(t,a={},...k)=>{const e=document.createElement(t);for(const n in a)n==='on'?e.onclick=a[n]:a[n]!=null&&a[n]!==false&&e.setAttribute(n,a[n]===true?'':a[n]);e.append(...k.flat().filter(x=>x!=null&&x!==false));return e};
 const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c]);
 const nf=(v,d)=>v.toLocaleString('en-CA',{maximumFractionDigits:d});
 const num=(v,u='')=>{if(v==null)return'no figure';const a=Math.abs(v),t=a>=1e12?nf(v/1e12,1)+'T':a>=1e9?nf(v/1e9,a<1e10?1:0)+'B':a>=1e6?nf(v/1e6,a<1e7?1:0)+'M':nf(v,a>=100?0:a>=10?1:a>=1?1:2);return u==='$'?(v<0?'-$':'$')+t.replace('-',''):u==='%'?t+'%':t};
 const KIND={worse:['Getting worse','▲'],better:['Good news','●'],odd:['Out of line','◆'],link:['Moves together','⟋'],record:['Record','★'],gap:['Uneven','◧'],trend:['Shift','➜'],junk:['Do not print','✕']};
 const FILTER=[['','All'],['worse','Getting worse'],['better','Good news'],['odd','Out of line'],['link','Linked'],['record','Records'],['gap','Uneven'],['kept','Kept']];
 const store={get(k){try{return JSON.parse(localStorage.getItem(k))||{}}catch{return{}}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch{}}};
 /* ---- charts ---- */
 const svg=(h,body,label)=>`<svg viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(label)}">${body}</svg>`,f1=n=>n.toFixed(1);
 const ticks=(a,b)=>{const r=b-a||1,s=10**Math.floor(Math.log10(r/2)),m=[1,2,2.5,5,10].find(m=>r/(s*m)<=3.2)*s,o=[];for(let v=Math.ceil(a/m-1e-9)*m;v<=b+1e-9;v+=m)o.push(+v.toPrecision(10));return o};
 const width=t=>String(t).length*6.1,cut=(t,n)=>t.length>n?t.slice(0,n-1)+'…':t;
 function line(c,d){
  const S=c.s,hi=S.find(s=>s.hi)||S[0],rest=S.filter(s=>s!==hi),n=Math.max(...S.map(s=>s.v.length)),all=S.flatMap(s=>s.v).filter(v=>v!=null);let lo=Math.min(...all),top=Math.max(...all);const st=c.step||1;
  if(c.many){const q=[...all].sort((a,b)=>a-b);top=Math.max(q[Math.floor(q.length*.99)],...hi.v.filter(v=>v!=null));lo=Math.min(q[Math.floor(q.length*.01)],...hi.v.filter(v=>v!=null))}
  if(!c.flip&&lo>=0&&lo<top*.5)lo=0;if(top===lo)top=lo+1;const h=132,L=4,R=W-4,T=16,B=h-18,x=i=>L+(R-L)*i/(n-1||1),y=v=>{const k=Math.max(0,Math.min(1,(v-lo)/(top-lo)));return c.flip?T+(B-T)*k:B-(B-T)*k};
  const path=v=>{let p='',pen=0;v.forEach((q,i)=>{if(q==null){pen=0;return}p+=(pen?'L':'M')+f1(x(i))+' '+f1(y(q));pen=1});return p};let o='';
  for(const t of ticks(lo,top)){if(c.flip&&t<1)continue;o+=`<path class="g" d="M${L} ${f1(y(t))}H${R}"/><text class="a" x="${L}" y="${f1(y(t)-3)}">${c.u==='rank'?'#'+t:num(t,c.u)}</text>`}
  for(const s of rest)o+=`<path class="${c.many?'bg':s.faint?'ft':'s2'}" d="${path(s.v)}"/>`;o+=`<path class="s1" d="${path(hi.v)}"/>`;
  let e=hi.v.length-1;while(e>0&&hi.v[e]==null)e--;o+=`<circle class="d1" cx="${f1(x(e))}" cy="${f1(y(hi.v[e]))}" r="4"/>`;const y0=c.x0,yr=i=>Math.floor(y0+i*st+1e-6);o+=`<text class="a" x="${L}" y="${h-4}">${yr(0)}</text><text class="a r" x="${R}" y="${h-4}">${yr(n-1)}</text>`;
  const key=(c.many?[[hi.n,'k1'],[`the other ${rest.length}`,'kb']]:S.length>1?S.map(s=>[s.n,s===hi?'k1':s.faint?'kf':'k2']):[]);
  return{html:(key.length?`<p class="key">${key.map(([t,k])=>`<span class="${k}">${esc(t)}</span>`).join('')}</p>`:'')+svg(h,o+'<path class="x" d=""/>',`${hi.n}: ${num(hi.v.find(v=>v!=null),c.u==='rank'?'':c.u)} to ${num(hi.v[e],c.u==='rank'?'':c.u)}`),
   move(px,py,g){const i=Math.max(0,Math.min(n-1,Math.round((px-L)/(R-L)*(n-1))));g.querySelector('.x').setAttribute('d',`M${f1(x(i))} ${T-6}V${B}`);let s=c.many?[hi]:S;if(c.many){let b=null,bd=9;for(const q of rest)if(q.v[i]!=null){const k=Math.abs(y(q.v[i])-py);if(k<bd){bd=k;b=q}}if(b)s=[hi,b]}const m=st<1?new Date(Date.UTC(yr(i),Math.round((y0+i*st-yr(i))/st)*st*12,1)).toLocaleDateString('en-CA',{month:'short',year:'numeric',timeZone:'UTC'}):yr(i);return[m,...s.filter(q=>q.v[i]!=null).map(q=>`${q.n}: ${c.u==='rank'?'#'+q.v[i]:num(q.v[i],c.u)}`)]}};
 }
 function bars(c){
  const R=c.rows,m=Math.max(...R.map(r=>r[1]),0),lo=Math.min(...R.map(r=>r[1]),0);
  if(R.length<=10){const h=R.length*25,vw=Math.max(46,...R.map(r=>width(num(r[1],c.u))+12)),lw=Math.min(132,Math.max(...R.map(r=>width(cut(r[0],20))))+8),z=lw+(W-lw-vw)*(-lo)/(m-lo||1),k=(W-lw-vw)/(m-lo||1);return{html:svg(h,R.map((r,i)=>`<g data-i="${i}"><rect class="hit" x="0" y="${i*25}" width="${W}" height="25"/><text class="l" x="0" y="${i*25+16}">${esc(cut(r[0],20))}</text><rect class="${r[2]?'b1':'b2'}" x="${f1(Math.min(z,z+r[1]*k))}" y="${i*25+6}" width="${f1(Math.max(1.5,Math.abs(r[1]*k)))}" height="13" rx="2.5"/><text class="v" x="${f1(Math.max(z,z+r[1]*k)+5)}" y="${i*25+16.5}">${num(r[1],c.u)}</text></g>`).join(''),R.map(r=>r[0]+' '+num(r[1],c.u)).join(', ')),tip:i=>[R[i][0],num(R[i][1],c.u),R[i][3]].filter(Boolean)}}
  const h=128,B=h-20,T=20,w=W/R.length,y=v=>B-(B-T)*(v-lo)/(m-lo||1),hi=R.findIndex(r=>r[2]);let o='';R.forEach((r,i)=>{const a=y(Math.max(0,r[1])),b=y(Math.min(0,r[1]));o+=`<g data-i="${i}"><rect class="hit" x="${f1(i*w)}" y="0" width="${f1(w)}" height="${B}"/><rect class="${r[2]?'b1':'b2'}" x="${f1(i*w+w*.14)}" y="${f1(a)}" width="${f1(w*.72)}" height="${f1(Math.max(1.5,b-a))}" rx="1.5"/></g>`});
  if(hi>=0){const t=`${R[hi][0]} ${num(R[hi][1],c.u)}`,x=Math.max(width(t)/2+2,Math.min(W-width(t)/2-2,hi*w+w/2));o+=`<text class="h m" x="${f1(x)}" y="${f1(Math.max(12,y(Math.max(...R.slice(Math.max(0,Math.floor(hi-width(t)/2/w)),hi+Math.ceil(width(t)/2/w)+1).map(r=>r[1])))-6))}">${esc(t)}</text>`}
  o+=`<text class="a" x="0" y="${h-5}">${esc(cut(R[0][0],22))} ${num(R[0][1],c.u)}</text><text class="a r" x="${W}" y="${h-5}">${esc(cut(R.at(-1)[0],22))} ${num(R.at(-1)[1],c.u)}</text>`;return{html:svg(h,o,`${R.length} bars, ${R[0][0]} highest, ${R.at(-1)[0]} lowest`),tip:i=>[R[i][0],num(R[i][1],c.u),`${i+1} of ${R.length}`]};
 }
 const nameOf=(c,d,i)=>c.ids==='hoods'?d.hoods?.[i]:c.ids==='iso'?d.names?.[c.p[i][2]]||c.p[i][2]:(c.names||[])[i];
 function strip(c,d){
  const v=c.v,ok=v.map((q,i)=>[q,i]).filter(q=>q[0]!=null).sort((a,b)=>a[0]-b[0]),lo=ok[0][0],hi=ok.at(-1)[0],r=ok.length>90?2.6:ok.length>40?3.2:4.2,h=ok.length>90?104:78,mid=h/2-6,x=q=>8+(W-16)*(q-lo)/(hi-lo||1),put=[],o=[];
  for(const[q,i]of ok){const px=x(q);let k=0,py=mid;for(;k<40;k++){py=mid+(k%2?1:-1)*Math.ceil(k/2)*r*1.25;if(!put.some(p=>Math.hypot(p[0]-px,p[1]-py)<r*1.9))break}put.push([px,Math.max(r+1,Math.min(h-22-r,py)),i])}
  const m=ok[ok.length>>1][0];o.push(`<path class="g" d="M${f1(x(m))} 4V${h-18}"/>`);for(const[px,py,i]of put)if(i!==c.hi)o.push(`<circle class="p2" cx="${f1(px)}" cy="${f1(py)}" r="${r}"/>`);const q=put.find(p=>p[2]===c.hi);if(q){const t=cut(nameOf(c,d,c.hi)||'',26),right=q[0]>W/2;o.push(`<circle class="d1" cx="${f1(q[0])}" cy="${f1(q[1])}" r="5.5"/><text class="h${right?' r':''}" x="${f1(right?Math.min(W,q[0]+8):Math.max(0,q[0]-8))}" y="${f1(Math.max(11,q[1]-11))}">${esc(t)}</text>`)}
  o.push(`<text class="a" x="0" y="${h-4}">${num(lo,c.u==='%'||c.u==='$'?c.u:'')}</text><text class="a r" x="${W}" y="${h-4}">${num(hi,c.u==='%'||c.u==='$'?c.u:'')}</text>`);const mx=x(m);if(mx>46&&mx<W-46)o.push(`<text class="a m" x="${f1(mx)}" y="${h-4}">middle ${num(m,c.u==='%'||c.u==='$'?c.u:'')}</text>`);
  return{html:svg(h,o.join(''),`${ok.length} dots from ${num(lo)} to ${num(hi)}`),near:put,tip:i=>[nameOf(c,d,i),num(c.v[i],c.u==='%'||c.u==='$'?c.u:'')+(c.u&&c.u!=='%'&&c.u!=='$'?' '+c.u:'')]};
 }
 function scatter(c,d){
  const P=c.p.map((p,i)=>[...p.slice(0,2),i]).filter(p=>p[0]!=null&&p[1]!=null&&!(c.ids==='hoods'&&(p[0]<0||p[1]<0))),lx=c.log?.[0]&&P.every(p=>p[0]>=0),ly=c.log?.[1]&&P.every(p=>p[1]>=0),mn=(k)=>Math.min(...P.map(p=>p[k]).filter(v=>v>0)),fx=lx?v=>Math.log10(Math.max(v,mn(0))):v=>v,fy=ly?v=>Math.log10(Math.max(v,mn(1))):v=>v;
  const X=P.map(p=>fx(p[0])),Y=P.map(p=>fy(p[1])),x0=Math.min(...X),x1=Math.max(...X),y0=Math.min(...Y),y1=Math.max(...Y),h=196,L=6,R=W-6,T=20,B=h-32,x=v=>L+(R-L)*(v-x0)/(x1-x0||1),y=v=>B-(B-T)*(v-y0)/(y1-y0||1);let o=`<text class="a" x="0" y="10">↑ ${esc(cut(c.y,46))}</text><path class="g" d="M0 ${B+7}H${W}"/>`;
  const r=P.length>120?2.8:3.4,put=P.map((p,i)=>[x(X[i]),y(Y[i]),p[2]]),hi=new Set(c.hi||[]);if(c.fit){let s='';for(let i=0;i<=30;i++){const v=x0+(x1-x0)*i/30,q=c.fit.reduce((a,k)=>a*v+k,0),yy=y(fy(q));if(yy>T-4&&yy<B+4)s+=(s?'L':'M')+f1(x(v))+' '+f1(yy)}o+=`<path class="fit" d="${s}"/>`}
  for(const q of put)if(!hi.has(q[2]))o+=`<circle class="p2" cx="${f1(q[0])}" cy="${f1(q[1])}" r="${r}"/>`;const taken=[];for(const q of put)if(hi.has(q[2])){const t=cut(nameOf(c,d,q[2])||'',24),right=q[0]>W*.6;let ty=q[1]-8<T?q[1]+15:q[1]-8;while(taken.some(v=>Math.abs(v-ty)<13))ty+=13;taken.push(ty);o+=`<circle class="d1" cx="${f1(q[0])}" cy="${f1(q[1])}" r="4.8"/><text class="h${right?' r':''}" x="${f1(q[0]+(right?-7:7))}" y="${f1(ty)}">${esc(t)}</text>`}
  const u=(v,w)=>num(v,w==='%'||w==='$'?w:''),xs=P.map(p=>p[0]);o+=`<text class="a" x="0" y="${h-13}">${u(Math.min(...xs),c.xu)}</text><text class="a r" x="${W}" y="${h-13}">${u(Math.max(...xs),c.xu)}</text><text class="a m" x="${W/2}" y="${h-1}">${esc(cut(c.x,48))} →</text>`;
  return{html:svg(h,o,`${P.length} dots, ${c.x} against ${c.y}`),near:put,tip:i=>[nameOf(c,d,i),`${cut(c.x,30)}: ${u(c.p[i][0],c.xu)}`,`${cut(c.y,30)}: ${u(c.p[i][1],c.yu)}`]};
 }
 function pie(c){const t=c.rows.reduce((a,r)=>a+r[1],0);let a=-Math.PI/2,o='';const cx=62,cy=62,r=58;c.rows.forEach((q,i)=>{const b=a+q[1]/t*2*Math.PI,g=.02,p=(k,w)=>[cx+k*Math.cos(w),cy+k*Math.sin(w)].map(f1).join(' '),big=b-a>Math.PI?1:0;o+=`<path data-i="${i}" class="${q[2]?'b1':i%2?'b2':'b3'}" d="M${p(r,a+g)}A${r} ${r} 0 ${big} 1 ${p(r,b-g)}L${p(30,b-g*1.9)}A30 30 0 ${big} 0 ${p(30,a+g*1.9)}Z"/>`;a=b;o+=`<rect class="${q[2]?'b1':i%2?'b2':'b3'}" x="142" y="${(124-c.rows.length*36)/2+i*36+6}" width="9" height="9" rx="2"/><text class="n" x="158" y="${(124-c.rows.length*36)/2+i*36+15}">${num(q[1],c.u)}</text><text class="l" x="158" y="${(124-c.rows.length*36)/2+i*36+29}">${esc(cut(q[0],26))}</text>`});return{html:svg(124,o,c.rows.map(r=>r[0]+' '+num(r[1],c.u)).join(', ')),tip:i=>[c.rows[i][0],num(c.rows[i][1],c.u)]}}
 function ranksOf(c){const x=v=>6+(W-12)*(v-1)/(c.n-1);let o='';const pt=c.rows.map((r,i)=>[x(r[1]),24+i*48]);o+=`<path class="lnk" d="M${pt.map(p=>p.map(f1).join(' ')).join('L')}"/>`;c.rows.forEach((r,i)=>{const[px,py]=pt[i],right=px>W/2;o+=`<path class="g" d="M6 ${py}H${W-6}"/><circle class="${i?'d1':'d2'}" cx="${f1(px)}" cy="${py}" r="6"/><text class="h${right?' r':''}" x="${f1(right?px+6:px-6)}" y="${py-11}">${esc(r[0])}: ${r[1]} of ${c.n}</text>`});return{html:svg(96,o+`<text class="a" x="0" y="92">1st</text><text class="a r" x="${W}" y="92">last</text>`,c.rows.map(r=>r.join(' rank ')).join(', '))}}
 function heat(c){const cw=(W-c.left)/c.cols.length,h=c.rows.length*18+16,m=Math.max(...c.v.flat());return{html:svg(h,c.rows.map((r,j)=>`<text class="l" x="0" y="${j*18+13}">${esc(cut(r,16))}</text>`+c.v[j].map((v,i)=>`<rect data-i="${j*c.cols.length+i}" class="b1" style="opacity:${(.06+.94*v/m).toFixed(2)}" x="${f1(c.left+i*cw)}" y="${j*18+1}" width="${f1(cw-1.5)}" height="16" rx="2"/>`).join('')).join('')+`<text class="a" x="${c.left}" y="${h-2}">${esc(c.cols[0])}</text><text class="a r" x="${W}" y="${h-2}">${esc(c.cols.at(-1))}</text>`,'heat map'),tip:i=>[c.rows[Math.floor(i/c.cols.length)]+', '+c.cols[i%c.cols.length],num(c.v[Math.floor(i/c.cols.length)][i%c.cols.length],c.u)]}}
 const DRAW={line,bars,strip,scatter,pie,ranks:ranksOf,heat};
 let tip=null;const say=(e,l)=>{tip||=document.body.appendChild(el('div',{class:'desk-tip'}));if(!l){tip.hidden=true;return}tip.replaceChildren(...l.map((t,i)=>el(i?'span':'b',{},t)));tip.hidden=false;const r=tip.getBoundingClientRect();tip.style.left=Math.max(4,Math.min(innerWidth-r.width-6,e.clientX-r.width/2))+'px';tip.style.top=(e.clientY-r.height-14<4?e.clientY+18:e.clientY-r.height-14)+'px'};
 function chart(c,d,o={}){
  const box=el('div',{class:'desk-chart'}),own=o.maps?.(c);if(own){box.append(own);return box}const D=DRAW[c.k];if(!D)return box;const r=D(c,d);box.innerHTML=r.html;const s=box.querySelector('svg');
  if(r.move||r.near||r.tip){s.onpointermove=e=>{const b=s.getBoundingClientRect(),k=W/b.width,x=(e.clientX-b.left)*k,y=(e.clientY-b.top)*k;if(r.move)return say(e,r.move(x,y,s));if(r.near){let q=null,m=14;for(const p of r.near){const t=Math.hypot(p[0]-x,p[1]-y);if(t<m){m=t;q=p}}return say(e,q&&r.tip(q[2]))}const i=e.target.closest('[data-i]')?.dataset.i;say(e,i!=null&&r.tip(+i))};s.onpointerleave=()=>{say();s.querySelector('.x')?.setAttribute('d','')}}
  return box;
 }
 const rowsOf=(c,d)=>c.k==='line'?[['time',...c.s.map(s=>s.n)],...Array.from({length:Math.max(...c.s.map(s=>s.v.length))},(_,i)=>[+(c.x0+i*(c.step||1)).toFixed(3),...c.s.map(s=>s.v[i]??'')])]:c.k==='strip'?[['name','value'],...c.v.map((v,i)=>[nameOf(c,d,i),v??''])]:c.k==='scatter'?[['name',c.x,c.y],...c.p.map((p,i)=>[nameOf(c,d,i),p[0],p[1]])]:c.k==='heat'?[['',...c.cols],...c.rows.map((r,i)=>[r,...c.v[i]])]:(c.rows||[]).map(r=>r.slice(0,2));
 const save=(n,t,type)=>{const u=URL.createObjectURL(new Blob([t],{type})),a=el('a',{href:u,download:n});document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),3000)};
 const cell=v=>{let s=String(v??'');if(/^[=+\-@\t]/.test(s)&&isNaN(+s))s="'"+s;return/[",\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s};
 /* ---- the panel ---- */
 function mount(root,o){
  const X={data:null,view:null,filter:'',n:12,open:null},key='desk-'+o.app,mem=store.get(key);mem.kept||={};mem.skip||={};mem.seen||='';let last=mem.seen;const memo=new Map();
  root.classList.add('newsdesk');if(o.theme)root.dataset.theme=o.theme;const head=el('header',{class:'desk-head'}),list=el('ol',{class:'desk-list'}),more=el('button',{class:'desk-more',on:()=>{X.n+=12;draw(1)}},'Show more');root.append(head,list,more);
  const eye=new IntersectionObserver(es=>{for(const e of es){const b=e.target,f=b.f;if(e.isIntersecting&&!b.done){b.done=1;b.replaceChildren(chart(f.c,b.d,o));b.style.minHeight=''}else if(!e.isIntersecting&&b.done&&Math.abs(e.boundingClientRect.top)>2600){b.style.minHeight=b.offsetHeight+'px';b.replaceChildren();b.done=0}}},{root:o.scroll||null,rootMargin:'240px 0px'});
  const HIGH={line:150,bars:128,strip:104,scatter:196,pie:124,ranks:96,maps:210,heat:150};
  function card(f,d){
   const k=KIND[f.k]||KIND.trend,b=el('div',{class:'desk-slot',style:`min-height:${(HIGH[f.c?.k]||0)}px`});b.f=f;b.d=d;const li=el('li',{class:'desk-card k-'+f.k,id:'f-'+f.id.replace(/[^\w-]/g,'_')}),kept=()=>!!mem.kept[f.id];
   const keep=el('button',{class:'keep','aria-pressed':String(kept()),on:()=>{if(kept())delete mem.kept[f.id];else mem.kept[f.id]={h:f.h,t:f.t,why:f.why,w:f.w,src:f.src,on:new Date().toISOString().slice(0,10)};store.set(key,mem);keep.setAttribute('aria-pressed',String(kept()));keep.textContent=kept()?'Kept':'Keep';bar()}},kept()?'Kept':'Keep');
   li.append(...[el('p',{class:'desk-kind'},el('i',{'aria-hidden':'true'},k[1]),k[0],f.p&&el('span',{},f.p),last&&f.since>last&&el('em',{},'New')),el('h3',{},f.h),el('p',{class:'desk-text'},f.t),f.why&&el('p',{class:'desk-why'},f.why),f.c?b:null,
    el('div',{class:'desk-acts'},keep,el('button',{on:()=>{mem.skip[f.id]=1;store.set(key,mem);li.classList.add('gone');setTimeout(()=>draw(1),170)}},'Skip'),o.go&&(!o.can||o.can(f))&&el('button',{on:()=>o.go(f)},o.goText?.(f)||'Show me'),el('button',{class:'dots','aria-expanded':'false',on:e=>{const x=li.querySelector('.desk-more-info'),h=x.hidden;x.hidden=!h;e.currentTarget.setAttribute('aria-expanded',String(h))}},'How sure?')),
    el('div',{class:'desk-more-info',hidden:true},f.checks&&el('ul',{class:'desk-checks'},f.checks.map(([t,v])=>el('li',{class:v?'y':'n'},(v?'Passed: ':'Failed: ')+t))),f.how&&el('p',{},f.how),f.w&&el('p',{},el('b',{},'Careful: '),f.w),el('p',{class:'desk-src'},f.src||''),f.c&&f.c.k!=='maps'&&el('button',{on:()=>save(f.id.replace(/\W+/g,'-')+'.csv','\ufeff'+rowsOf(f.c,d).map(r=>r.map(cell).join(',')).join('\r\n'),'text/csv')},'Get the numbers (CSV)'))].filter(Boolean));
   if(f.c)eye.observe(b);return li;
  }
  const pool=()=>{const d=X.view||X.data;return d?d.f.filter(f=>X.filter==='kept'||!mem.skip[f.id]):[]};
  const match=f=>!X.filter||(X.filter==='kept'?mem.kept[f.id]:X.filter==='record'?/record|trend/.test(f.k):X.filter==='odd'?/odd|junk/.test(f.k):f.k===X.filter);
  function bar(){
   const d=X.view||X.data;if(!d)return;const p=pool(),tested=Object.entries(X.data.tested||{}).filter(([k])=>!/false alarm/.test(k)).reduce((a,[,v])=>a+v,0),fake=Object.entries(X.data.tested||{}).find(([k])=>/false alarm/.test(k)),kept=Object.keys(mem.kept).length,skips=Object.keys(mem.skip).length,fresh=last?d.f.filter(f=>f.since>last).length:0;
   head.replaceChildren(el('div',{class:'desk-title'},el('h2',{},X.title||'News desk'),o.close&&el('button',{class:'desk-x','aria-label':'Hide the news desk',on:o.close},'Hide')),el('p',{class:'desk-sub'},`${tested?big(tested)+' checks run, ':''}${d.f.length} worth a look${fresh?`, ${fresh} new since you were last here`:''}.`),
    el('div',{class:'desk-filter',role:'group','aria-label':'Kind of story'},FILTER.filter(([k])=>!k||(k==='kept'?kept:p.some(f=>{const s=X.filter;X.filter=k;const r=match(f);X.filter=s;return r}))).map(([k,t])=>el('button',{'aria-pressed':String(X.filter===k),on:()=>{X.filter=k;X.n=12;draw()}},t+(k==='kept'?' '+kept:'')))),
    X.filter==='kept'&&kept?el('div',{class:'desk-acts'},el('button',{on:e=>{const t=Object.values(mem.kept).map(f=>`${f.h}\n${f.t}${f.why?'\n'+f.why:''}${f.w?'\nCareful: '+f.w:''}\nSource: ${f.src||''}`).join('\n\n');navigator.clipboard.writeText(t).then(()=>e.target.textContent='Copied',()=>save('stories.txt',t,'text/plain'))}},'Copy them all as notes')):'',
    skips&&X.filter!=='kept'?el('button',{class:'desk-undo',on:()=>{mem.skip={};store.set(key,mem);draw()}},`Bring back ${skips} skipped`):'');
   if(fake)head.querySelector('.desk-sub').title=`${fake[0]}: ${fake[1]}`;
  }
  const big=n=>n>=1e6?(n/1e6).toFixed(1)+' million':n.toLocaleString('en-CA');
  function draw(stay){
   if(!X.data)return;bar();const d=X.view||X.data,l=pool().filter(match),show=l.slice(0,X.n),have=new Map([...list.children].map(e=>[e.id,e]));eye.takeRecords();
   list.replaceChildren(...show.map(f=>{const id='f-'+f.id.replace(/[^\w-]/g,'_');return stay&&have.get(id)&&!have.get(id).classList.contains('gone')?have.get(id):card(f,{...X.data,...d})}));if(!show.length)list.append(el('li',{class:'desk-none'},X.filter?'Nothing of that kind here.':'Nothing stands out here.'));more.hidden=l.length<=X.n;if(!stay)(o.scroll||root).scrollTop=0;
  }
  const get=u=>memo.get(u)||memo.set(u,fetch(u).then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).catch(e=>{memo.delete(u);throw e})).get(u);
  X.load=()=>get(o.src).then(j=>{X.data=j;mem.seen=j.made.slice(0,10);store.set(key,mem);draw();return j},()=>{head.replaceChildren(el('h2',{},'News desk'),el('p',{class:'desk-sub'},'The findings did not load. Try again in a minute.'))});
  /* show a subset: a filter over the main file, or another file of the same shape */
  let turn=0,was='';X.focus=async(id,title,pick,url)=>{if(id===was)return;was=id;const t=++turn;X.title=title;X.n=12;let v=null;if(url)v=await get(url).catch(()=>null);if(t!==turn)return;X.view=v||(pick&&X.data?{...X.data,f:X.data.f.filter(pick)}:null);if(X.view&&!X.filter||X.data)draw()};
  X.refresh=()=>draw(1);X.add=f=>{X.data.f.unshift(f);draw()};X.chart=(c,d)=>chart(c,d||X.data||{},o);return X;
 }
 return{mount,chart,num};
})();
window.Desk=Desk;
