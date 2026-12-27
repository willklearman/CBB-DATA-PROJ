// Draws the trend charts. chart(spec) returns an element that redraws itself to fit the screen.
// Kinds: dots (scatter), lines, bars, pairs (two dots per row). Colors: 0 gray, 1 blue, 2 orange.
{
const NS='http://www.w3.org/2000/svg',C=c=>`var(--c${c})`;
const s=(t,a={},...k)=>{const e=document.createElementNS(NS,t);for(const n in a)if(a[n]!=null)e.setAttribute(n,a[n]);e.append(...k);return e};
const h=(t,p={},...k)=>{const e=document.createElement(t);Object.assign(e,p);e.append(...k);return e};
const season=v=>`${v-1}-${String(v).slice(2)}`;
const fmt=(ax,v)=>ax.season?`’${String(v).slice(2)}`:ax.neg?String(Math.abs(v)):+v.toFixed(2)+(ax.unit||'');
function ticks(ax,n){if(ax.ticks)return ax.ticks;const step0=(ax.hi-ax.lo)/n,p=10**Math.floor(Math.log10(step0)),st=[1,2,2.5,5,10].map(x=>x*p).find(x=>x>=step0),o=[];for(let v=Math.ceil(ax.lo/st)*st;v<=ax.hi+1e-9;v+=st)o.push(+v.toFixed(6));return o}
const hit=(a,b)=>a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h;

function draw(d,W,tip){
 const small=W<560,rowed=d.type==='bars'||d.type==='pairs',svg=s('svg',{role:'img'}),marks=[];
 const T=(x,y,t,a={})=>{const e=s('text',{x,y,...a});e.textContent=t;svg.append(e);return e};
 const wide=t=>String(t).length*(small?6.4:6.9);
 if(rowed){
  const pairs=d.type==='pairs',vals=d.rows.flatMap(r=>pairs?[r.a,r.b]:[r.v]),stack=small&&Math.max(...d.rows.map(r=>r.label.length))>17;
  const L=stack?6:Math.min(W*.45,Math.max(...d.rows.map(r=>wide(r.label)))+18),R=pairs&&d.rows[0].ta?(small?74:96):58,rh=stack?48:pairs?30:34,top=pairs?26:8,H=top+d.rows.length*rh+52;
  let lo=d.lo??Math.min(...vals,d.mid??0),hi=d.hi??Math.max(...vals,d.mid??0);const pad=(hi-lo)*.04;if(d.lo==null&&lo<(d.mid??0))lo-=(hi-lo)*.16;if(d.hi==null)hi+=pad;
  const X=v=>L+(v-lo)/(hi-lo)*(W-L-R),mid=d.mid??lo,f=v=>(d.plus&&v>0?'+':'')+v.toFixed(d.d??1).replace('-','−')+(d.unit||'');
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
  if(d.mid!=null)svg.append(s('line',{x1:X(mid),x2:X(mid),y1:top-4,y2:H-46,stroke:'var(--soft)','stroke-width':1.5,'stroke-dasharray':d.mid?'6 4':null}));
  d.rows.forEach((r,i)=>{const y=top+i*rh+(stack?33:rh/2);
   T(stack?0:L-12,stack?y-17:y+4.5,r.label,{'text-anchor':stack?'start':'end',class:'b',style:'font-weight:400'});
   if(pairs){svg.append(s('line',{x1:X(r.a),x2:X(r.b),y1:y,y2:y,stroke:C(r.a>=r.b?1:2),'stroke-opacity':.35,'stroke-width':7}));
    for(const[v,c]of[[r.b,2],[r.a,1]])svg.append(s('circle',{cx:X(v),cy:y,r:6.5,fill:C(c),stroke:'var(--bg)','stroke-width':2}));
    if(r.ta){T(W-(small?40:52),y+4.5,r.ta,{'text-anchor':'end',class:'b'});T(W-2,y+4.5,r.tb,{'text-anchor':'end'})}
    marks.push({x:(X(r.a)+X(r.b))/2,y,row:rh/2,t:`${r.label}: ${d.names[0]} ${r.ta}, ${d.names[1]} ${r.tb}`})}
   else{const a=X(Math.min(mid,r.v)),b=X(Math.max(mid,r.v)),w=Math.max(b-a,2),q=Math.min(4,w);const right=r.v>=mid,p=right?`M${a},${y-9}h${w-q}q${q},0 ${q},${q}v${18-2*q}q0,${q} ${-q},${q}h${-(w-q)}z`:`M${b},${y-9}h${-(w-q)}q${-q},0 ${-q},${q}v${18-2*q}q0,${q} ${q},${q}h${w-q}z`;
    svg.append(s('path',{d:p,fill:C(r.hi?1:0)}));T(right?b+7:a-7,y+4.5,f(r.v),{'text-anchor':right?'start':'end',class:'b'});marks.push({x:(a+b)/2,y,row:rh/2,t:`${r.label}: ${f(r.v)}`})}});
  const cap=d.xlabel||'',cut=wide(cap)>W-20?cap.lastIndexOf(' ',Math.ceil(cap.length/2)+4):-1,cx=wide(cap)>W-L-R?W/2:L+(W-L-R)/2;
  (cut>0?[cap.slice(0,cut),cap.slice(cut+1)]:[cap]).forEach((t,i,a)=>T(cx,H-10-(a.length-1-i)*16,t,{'text-anchor':'middle'}));
  return{svg,H,marks}}
 const H=small?380:460,ends=d.type==='lines'&&d.series.length>1,L=46,R=ends?Math.min(W*.3,Math.max(...d.series.map(q=>q.name.length>18?0:wide(q.name)))+16):18,top=30,bot=44;
 let xs=d.x;if(xs.season){const a=(d.points||d.series.flatMap(q=>q.pts)).map(p=>p[0]);xs={...xs,lo:Math.min(...a)-.6,hi:Math.max(...a)+.6}}
 const X=v=>L+(v-xs.lo)/(xs.hi-xs.lo)*(W-L-R),Y=v=>H-bot-(v-d.y.lo)/(d.y.hi-d.y.lo)*(H-bot-top);
 svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
 for(const v of ticks(d.y,5)){svg.append(s('line',{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:'var(--line)'}));T(L-8,Y(v)+4.5,fmt(d.y,v),{'text-anchor':'end'})}
 const xt=xs.season?Array.from({length:Math.round(xs.hi-xs.lo)},(_,i)=>Math.ceil(xs.lo)+i).filter((v,i,a)=>(a.at(-1)-v)%(small?4:2)===0):ticks(xs,small?4:7);
 for(const v of xt)T(X(v),H-bot+20,fmt(xs,v),{'text-anchor':'middle'});
 T(L-38,14,d.y.label,{});T(L+(W-L-R)/2,H-4,xs.season?'Season (’27 means 2026-27)':xs.label,{'text-anchor':'middle'});
 const boxes=[],label=(x,y,t,near=11)=>{const w=wide(t)+6;for(const[dx,dy,a]of[[near,4,'start'],[-near,4,'end'],[0,-near-3,'middle'],[0,near+13,'middle'],[near,-12,'start'],[-near,-12,'end'],[near,20,'start'],[-near,20,'end']]){const bx={x:a==='start'?x+dx:a==='end'?x+dx-w:x-w/2,y:y+dy-13,w,h:17};if(bx.x<2||bx.x+w>W-2||bx.y<16||bx.y+17>H-bot+4||boxes.some(b=>hit(b,bx)))continue;boxes.push(bx);T(x+dx,y+dy,t,{'text-anchor':a,class:'b'});return true}return false};
 if(d.trend){const[m,b]=d.trend,pts=[];for(let i=0;i<=60;i++){const v=xs.lo+(xs.hi-xs.lo)*i/60,w=m*v+b;if(w>=d.y.lo&&w<=d.y.hi)pts.push([X(v),Y(w)])}if(pts.length)svg.append(s('path',{d:'M'+pts.map(p=>p.join()).join('L'),stroke:'var(--soft)','stroke-width':1.5,'stroke-dasharray':'6 4',fill:'none'}))}
 if(d.mark){svg.append(s('line',{x1:X(d.mark.x),x2:X(d.mark.x),y1:top,y2:H-bot,stroke:C(1),'stroke-width':2}));boxes.push({x:X(d.mark.x)-3,y:top,w:6,h:H-bot-top});label(X(d.mark.x),top+14,d.mark.text+' now',8)}
 if(d.type==='dots'){
  const P=[...d.points].sort((a,b)=>(a[3]===1?3:a[3])-(b[3]===1?3:b[3])),many=P.length>150;
  for(const p of P){const g=p[3]===0,r=g?(many?3.6:4.6):p[4]?8:6;svg.append(s('circle',{cx:X(p[0]),cy:Y(p[1]),r,fill:C(p[3]),'fill-opacity':g?.6:1,stroke:g?null:'var(--bg)','stroke-width':g?null:2}));if(!g)boxes.push({x:X(p[0])-r,y:Y(p[1])-r,w:2*r,h:2*r});marks.push({x:X(p[0]),y:Y(p[1]),t:xs.season?`${p[2]}: ${p[1]}${d.y.unit||''}`:p[2],w:g?1:0})}
  for(const p of [...P].reverse().filter(p=>p[4]))label(X(p[0]),Y(p[1]),p[5]||p[2]);
 }else{
  const endY=[];for(const q of [...d.series].sort((a,b)=>(a.color===1?3:a.color)-(b.color===1?3:b.color))){
   let run=[],runs=[run],last=null;for(const p of q.pts){if(xs.season&&last!=null&&p[0]-last>1){run=[];runs.push(run)}run.push(p);last=p[0]}
   for(const a of runs)svg.append(s('path',{d:'M'+a.map(p=>`${X(p[0])},${Y(p[1])}`).join('L'),fill:'none',stroke:C(q.color),'stroke-width':q.color?2.5:2,'stroke-linejoin':'round','stroke-linecap':'round'}));
   for(const p of q.pts){if(q.color||q.pts.length<16)svg.append(s('circle',{cx:X(p[0]),cy:Y(p[1]),r:4.5,fill:C(q.color),stroke:'var(--bg)','stroke-width':1.5}));marks.push({x:X(p[0]),y:Y(p[1]),t:`${q.name}, ${xs.season?season(p[0]):xs.neg?-p[0]+' min left':fmt(xs,p[0])}: ${p[1]}${d.y.unit||''}${p[2]?` (${p[2]})`:''}`,w:q.color?0:1})}
   const e=q.pts.at(-1);if(ends&&q.name.length<=18)endY.push({y:Y(e[1]),x:X(e[0]),n:q.name,b:q.color===1})}
  endY.sort((a,b)=>a.y-b.y);for(let i=1;i<endY.length;i++)endY[i].y=Math.max(endY[i].y,endY[i-1].y+16);
  for(const e of endY)T(e.x+11,e.y+4.5,e.n,e.b?{class:'b'}:{});
  for(const[x,t]of d.callouts||[]){const p=d.series.at(-1).pts.find(p=>p[0]===x);if(p){boxes.push({x:X(x)-5,y:Y(p[1])-5,w:10,h:10});const v=d.series.at(-1).pts.map(q=>q[1]),low=p[1]<=Math.min(...v),w=wide(t)+6,y=Y(p[1])+(low?21:-12);T(Math.min(X(x),W-R-w/2+8),y,t,{'text-anchor':'middle',class:'b'})}}
 }
 return{svg,H,marks}}

function legend(d){const items=d.type==='pairs'?d.names.map((n,i)=>[n,i+1]):d.type==='dots'&&d.legend?d.legend.map((n,i)=>[n,d.points.some(p=>p[3]===i)?i:null]).filter(q=>q[1]!=null):d.type==='lines'&&d.series.some(q=>q.name.length>18)?d.series.map(q=>[q.name,q.color]):[];
 return items.length>1||d.type==='pairs'?h('ul',{className:'key'},...items.map(([n,c])=>{const i=h('i');i.style.background=C(c);return h('li',{},i,n)})):null}
function table(d){let head,rows;
 if(d.type==='bars'){head=['',d.xlabel||''];rows=d.rows.map(r=>[r.label,r.v+(d.unit||'')])}
 else if(d.type==='pairs'){head=['',...d.names];rows=d.rows.map(r=>[r.label,r.ta,r.tb])}
 else if(d.type==='lines'){const xs=[...new Set(d.series.flatMap(q=>q.pts.map(p=>p[0])))].sort((a,b)=>a-b);head=[d.x.label,...d.series.map(q=>q.name)];rows=xs.map(x=>[d.x.season?season(x):fmt(d.x,x),...d.series.map(q=>q.pts.find(p=>p[0]===x)?.[1]??'')])}
 else{head=['',d.x.label,d.y.label];rows=[...d.points].sort((a,b)=>(b[3]===1)-(a[3]===1)||b[1]-a[1]).slice(0,60).map(p=>[p[2],d.x.season?season(p[0]):p[0],p[1]])}
 return h('details',{className:'nums'},h('summary',{},'See the numbers'),h('div',{className:'scroll'},h('table',{},h('thead',{},h('tr',{},...head.map((t,i)=>h('th',{className:i?'p':'p t'},t)))),h('tbody',{},...rows.map(r=>h('tr',{},...r.map((t,i)=>h('td',{className:i?'':'t'},String(t)))))))))}

window.chart=(d,title)=>{const plot=h('div',{className:'plot'}),tip=h('div',{className:'tip',hidden:true}),key=legend(d);let now,w0;
 const paint=()=>{const w=Math.round(plot.clientWidth);if(!w||w===w0)return;w0=w;now=draw(d,w);now.svg.setAttribute('aria-label',title||'Chart');plot.replaceChildren(now.svg,tip);tip.hidden=true};
 const move=e=>{if(!now)return;const b=plot.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top;let m=null,best=1e9;for(const k of now.marks){const r=k.row?(Math.abs(k.y-y)<=k.row?Math.abs(k.y-y):1e9):Math.hypot(k.x-x,k.y-y)+(k.w||0)*4;if(r<best){best=r;m=k}}
  if(!m||best>(m.row?m.row:34)){tip.hidden=true;return}tip.hidden=false;tip.textContent=m.t;const tw=tip.offsetWidth;tip.style.left=Math.max(0,Math.min(m.x-tw/2,b.width-tw))+'px';const up=m.y-tip.offsetHeight-14;tip.style.top=(up<0?m.y+14:up)+'px'};
 plot.onpointermove=move;plot.onpointerdown=move;plot.onpointerleave=()=>tip.hidden=true;new ResizeObserver(paint).observe(plot);
 return h('div',{},...(key?[key]:[]),plot,table(d))};
}
