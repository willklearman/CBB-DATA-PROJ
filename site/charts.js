// Draws the trend charts. chart(spec) returns an element that redraws itself to fit the screen. With fill, it's as tall as the room left on the first screen.
// Kinds: dots (scatter, with team logos when a point carries a team id), lines, bars, pairs (two dots per row), cols (one bar per game), court (shot map), strips (one stripe per game, colored by who was ahead), rings (a clock around each logo), faces (players' photos on a map).
// Colors: 0 gray, 1 orange (the star of the show), 2 blue. An axis has plain words (label) with the exact meaning in small print under it (small). plain.py writes both.
{
const NS='http://www.w3.org/2000/svg',C=c=>`var(--c${c})`;
const s=(t,a={},...k)=>{const e=document.createElementNS(NS,t);for(const n in a)if(a[n]!=null)e.setAttribute(n,a[n]);e.append(...k.filter(x=>x!=null));return e};
const h=(t,p={},...k)=>{const e=document.createElement(t);Object.assign(e,p);e.append(...k);return e};
const season=v=>`${v-1}-${String(v).slice(2)}`;
const fmt=(ax,v)=>ax.season?`’${String(v).slice(2)}`:ax.neg?String(Math.abs(v)):(ax.plus&&v>0?'+':'')+String(+v.toFixed(2)).replace('-','−')+(ax.unit||'');
function ticks(ax,n){if(ax.ticks)return ax.ticks;const step0=(ax.hi-ax.lo)/n,p=10**Math.floor(Math.log10(step0)),st=[1,2,2.5,5,10].map(x=>x*p).find(x=>x>=step0),o=[];for(let v=Math.ceil(ax.lo/st)*st;v<=ax.hi+1e-9;v+=st)o.push(+v.toFixed(6));return o}
// A team logo centered on x,y. If the picture won't load, a plain dot takes its place.
const logo=(id,x,y,z,c=0)=>{const e=s('image',{href:`logos/${id}.png`,x:x-z/2,y:y-z/2,width:z,height:z,style:`--i:${Math.round(x/22)}`});e.onerror=()=>e.replaceWith(s('circle',{cx:x,cy:y,r:6,fill:C(c),stroke:'var(--bg)','stroke-width':2}));return e};
const hit=(a,b)=>a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h;

function draw(d,W,mini,room){
 const TH=mini>1?mini:250;   // every thumbnail is this tall, so the past trends page lines up
 if(d.hang&&W<560&&!mini)d={type:'bars',tight:1,lo:0,d:0,xlabel:d.y.label,xsmall:d.y.small,rows:d.rows.map(r=>({...r,name:r.label,label:'',v:-r.v}))};   // a phone is too narrow for a whole conference side by side, so the bars run across instead
 const small=W<560,rowed=d.type==='bars'||d.type==='pairs',svg=s('svg',{role:'img'}),marks=[];
 const T=(x,y,t,a={})=>{const e=s('text',{x,y,...a});e.textContent=t;svg.append(e);return e};
 const wide=t=>String(t).length*(small?7.2:8.1);
 // Break an axis title into as many lines as it needs, all about the same length
 const fold=(t,w=small?7:7.7,room=W-8)=>{if(!t)return[];const n=Math.ceil(String(t).length*w/room),out=[''];for(const word of String(t).split(' ')){const now=out.at(-1);if(now&&(now.length+word.length+1>t.length/n+5||(now.length+word.length+1)*w>room))out.push(word);else out[out.length-1]=now?now+' '+word:word}return out};
 const titled=(big,fine,room)=>mini?[]:[...fold(big,undefined,room).map(t=>[t,'ax']),...fold(fine,small?6.1:6.4,room).map(t=>[t,'fine'])];
 // The label for the up-and-down axis runs up the left side, right next to its numbers
 const side=(lines,y0,y1)=>{const m=(y0+y1)/2;lines.forEach(([t,c],i)=>T(0,0,t,{'text-anchor':'middle',class:c,transform:`translate(${13+16*i},${m}) rotate(-90)`}))},gutter=(ax,n,lines)=>Math.max(...ticks(ax,n).map(v=>fmt(ax,v).length))*(small?7.2:8)+12+(ax.unit==='%'?5:0)+16*lines.length+(lines.length?4:0);
 if(d.type==='court'){
  // Half court seen from above, basket at the top. Feet to pixels: 50 wide, 34 deep.
  const DEEP=33,cap=titled('Where the shots come from','A bigger hexagon means more shots from that spot'),k=Math.min(W/50,(mini?TH-10:room?room-24-16*cap.length:small?400:560)/DEEP),ox=(W-50*k)/2,H=mini?TH:Math.round(DEEP*k)+16+16*cap.length,X=v=>ox+(v+25)*k,Y=v=>v*k+2,line={fill:'none',stroke:'#b5b5b5','stroke-width':1.5};
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
  const hoop=4.25,r3=22.146,cy=9.9;   // the corner lines are 21'8" out and meet the arc about 10 feet from the baseline
  svg.append(s('path',{...line,d:`M${X(-25)},${Y(0)}H${X(25)}V${Y(DEEP)}M${X(-25)},${Y(0)}V${Y(DEEP)}`}),s('path',{...line,d:`M${X(-6)},${Y(0)}V${Y(19)}H${X(6)}V${Y(0)}M${X(-6)},${Y(19)}A${6*k},${6*k} 0 0 0 ${X(6)},${Y(19)}`}),s('path',{...line,d:`M${X(-21.65)},${Y(0)}V${Y(cy)}A${r3*k},${r3*k} 0 0 0 ${X(21.65)},${Y(cy)}V${Y(0)}`}));
  const most=[...d.shots].sort((a,b)=>b[2]-a[2])[Math.min(5,d.shots.length-1)][2],R=1.4*k,shade=v=>{const t=Math.max(-1,Math.min(1,v/35)),to=t>0?[232,89,12]:[31,111,181],mid=[208,208,208],q=Math.abs(t);return`rgb(${mid.map((m,i)=>Math.round(m+(to[i]-m)*q))})`};
  for(const[x,y,n,v]of d.shots){if(y>DEEP-1||y<0)continue;const r=R*Math.max(.26,Math.min(1,Math.sqrt(n/most))),p=[0,1,2,3,4,5].map(i=>{const a=Math.PI/3*i+Math.PI/6;return`${(X(x)+r*Math.cos(a)).toFixed(1)},${(Y(y)+r*Math.sin(a)).toFixed(1)}`}).join(' ');svg.append(s('polygon',{class:'hex',style:`--i:${Math.hypot(x,y-4.25).toFixed(0)}`,points:p,fill:shade(v)}));marks.push({x:X(x),y:Y(y),t:`${n} shot${n>1?'s':''} from here. This area: ${Math.abs(v)} points per 100 shots ${v<0?'worse':'better'} than D1`})}
  svg.append(s('path',{fill:'none',stroke:'var(--ink)','stroke-width':2,d:`M${X(-3)},${Y(3.4)}H${X(3)}`}),s('circle',{cx:X(0),cy:Y(hoop+.6),r:.75*k,fill:'none',stroke:'var(--ink)','stroke-width':2}));
  cap.forEach(([t,c],i)=>T(W/2,H-4-16*(cap.length-1-i),t,{'text-anchor':'middle',class:c}));
  return{svg,H,marks}}
 if(rowed){
  const pairs=d.type==='pairs',vals=d.rows.flatMap(r=>pairs?[r.a,r.b]:[r.v]),faces=!mini&&d.rows.some(r=>r.id),longest=Math.max(...d.rows.map(r=>wide(r.label)))+18+(faces?34:0),stack=small?longest>137:longest>W*.5;
  const L=stack?6:longest,tw=k=>Math.max(...d.rows.map(r=>String(r[k]||'')).map(v=>v.length+(v.endsWith('%')?.9:0)))*(small?7.4:8)+(small?8:12),R=pairs&&d.rows[0].ta?tw('ta')+tw('tb')+12:58,cap=titled(d.xlabel,d.xsmall),rh0=stack?48:d.tight?27:pairs?30:34,rh=room&&!mini?Math.max(rh0,Math.min(stack?62:54,(room-(pairs?26:8)-(pairs?40:20)-16*cap.length)/d.rows.length)):rh0,thick=Math.min(14,rh*.27),rows=mini?d.rows.slice(0,Math.floor(TH/rh)):d.rows,top=mini?(TH-rows.length*rh)/2:pairs?26:8,floor=top+rows.length*rh+(mini?4:6),H=mini?TH:floor+(pairs?24:8)+16*cap.length+6;
  let lo=d.lo??Math.min(...vals,d.mid??0),hi=d.hi??Math.max(...vals,d.mid??0);const pad=(hi-lo)*.04;if(d.lo==null&&lo<(d.mid??0))lo-=(hi-lo)*.16;if(d.hi==null)hi+=pad;
  const X=v=>L+(v-lo)/(hi-lo)*(W-L-R),mid=d.mid??lo,f=v=>(d.plus&&v>0?'+':'')+v.toFixed(d.d??1).replace('-','−')+(d.unit||'');
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
  if(d.mid!=null&&!stack)svg.append(s('line',{x1:X(mid),x2:X(mid),y1:top-4,y2:floor,stroke:'var(--soft)','stroke-width':1.5,'stroke-dasharray':d.mid?'6 4':null}));
  if(pairs&&!mini){   // a scale along the bottom, and a dot over each column of numbers to say whose it is
   const ax={lo,hi,unit:d.unit,plus:lo<0&&hi>0};for(const v of ticks(ax,small?3:5)){svg.append(s('line',{x1:X(v),x2:X(v),y1:top-4,y2:floor,stroke:'var(--line)'}));T(X(v),floor+17,fmt(ax,v),{'text-anchor':'middle'})}
   if(d.rows[0].ta)[['ta',1,W-2-tw('tb')],['tb',2,W-2]].forEach(([k,c,x])=>svg.append(s('circle',{cx:x-(tw(k)-(small?8:12))/2,cy:top-12,r:5,fill:C(c)})))}
  rows.forEach((r,i)=>{const y=top+i*rh+(stack?33:rh/2);
   if(d.mid!=null&&stack)svg.append(s('line',{x1:X(mid),x2:X(mid),y1:y-12,y2:y+12,stroke:'var(--soft)','stroke-width':1.5,'stroke-dasharray':d.mid?'5 4':null}));
   T(stack?(r.id&&faces?30:0):L-12-(faces?34:0),stack?y-17:y+4.5,r.label,{'text-anchor':stack?'start':'end',class:'b',style:'font-weight:400'});if(r.id&&faces)svg.append(logo(r.id,stack?12:L-26,stack?y-22:y,stack?22:26));
   if(pairs){const half=(X(r.a)+X(r.b))/2;svg.append(s('line',{class:'gap',style:`--i:${i}`,x1:X(r.a),x2:X(r.b),y1:y,y2:y,stroke:C(r.a>=r.b?1:2),'stroke-opacity':.35,'stroke-width':7}));
    for(const[v,c]of[[r.b,2],[r.a,1]])svg.append(s('circle',{class:'pull',style:`--i:${i};--from:${(half-X(v)).toFixed(1)}px`,cx:X(v),cy:y,r:6.5,fill:C(c),stroke:'var(--bg)','stroke-width':2}));
    if(r.ta){T(W-2-tw('tb'),y+4.5,r.ta,{'text-anchor':'end',class:'b'});T(W-2,y+4.5,r.tb,{'text-anchor':'end'})}
    marks.push({x:(X(r.a)+X(r.b))/2,y,row:rh/2,t:`${r.label}: ${d.names[0]} ${r.ta}, ${d.names[1]} ${r.tb}`})}
   else{const a=X(Math.min(mid,r.v)),b=X(Math.max(mid,r.v)),w=Math.max(b-a,2);const right=r.v>=mid,p=`M${a},${y-thick}h${w}v${2*thick}h${-w}z`;
    svg.append(s('path',{class:'grow'+(right?'':' back'),style:`--i:${i}`,d:p,fill:C(r.hi?1:0)}));T(right?b+7:a-7,y+4.5,f(r.v),{'text-anchor':right?'start':'end',class:'b val',style:`--i:${i}`});marks.push({x:(a+b)/2,y,row:rh/2,t:`${r.name||r.label}: ${r.say||f(r.v)}`})}});
  const cx=Math.max(0,...cap.map(([t])=>t.length))*7.5>W-L-R?W/2:L+(W-L-R)/2;cap.forEach(([t,c],i)=>T(cx,H-6-(cap.length-1-i)*16,t,{'text-anchor':'middle',class:c}));
  return{svg,H,marks}}
 if(d.type==='strips'){
  // Each row is a game from start to finish. Orange is ahead, blue is behind, and darker means by more.
  const cap=titled(d.xlabel,d.xsmall),n=d.rows.length,top=mini?0:26,bot=mini?0:26+16*cap.length,rh=mini?TH/n:room?Math.max(small?25:27,Math.min(44,(room-top-bot)/n)):small?27:31,H=mini?TH:Math.round(top+n*rh+bot),L=mini?0:small?34:46+Math.max(...d.rows.map(r=>wide(r.label))),R=mini?0:small?66:78,X=v=>L+v/40*(W-L-R),gap=mini?1:small?3:4;
  const tone=m=>m?`color-mix(in srgb,${C(m>0?1:2)} ${Math.abs(m)<6?45:Math.abs(m)<15?72:100}%,var(--bg))`:'#d9d9d9';
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
  d.rows.forEach((r,i)=>{const y=top+i*rh,g=s('g',{class:'grow',style:`--i:${i}`});
   for(let k=0;k<r.lead.length;){const c=tone(r.lead[k][1]);let j=k+1;while(j<r.lead.length&&tone(r.lead[j][1])===c)j++;const a=X(r.lead[k][0]),b=X(j<r.lead.length?r.lead[j][0]:40);if(b>a)g.append(s('rect',{x:a.toFixed(1),y:(y+gap/2).toFixed(1),width:(b-a+.4).toFixed(1),height:(rh-gap).toFixed(1),fill:c}));k=j}
   svg.append(g);if(mini)return;
   if(r.id)svg.append(logo(r.id,L-20,y+rh/2,small?20:23));else if(small)T(L-7,y+rh/2+4.5,r.label.slice(0,3).toUpperCase(),{'text-anchor':'end',class:'fine'});
   if(!small)T(L-38,y+rh/2+4.5,r.label,{'text-anchor':'end'});T(W-2,y+rh/2+4.5,r.score,{'text-anchor':'end',class:r.won?'b':null})});
  svg.append(s('line',{x1:X(20),x2:X(20),y1:mini?0:6,y2:H-bot,stroke:'var(--ink)','stroke-width':mini?1.5:2}));
  if(!mini){T(X(10),16,'First half',{'text-anchor':'middle',class:'b'});T(X(30),16,'Second half',{'text-anchor':'middle',class:'b'});for(const v of[0,10,20,30,40])T(X(v),H-bot+17,v,{'text-anchor':'middle'});cap.forEach(([t,c],i)=>T(W/2,H-4-16*(cap.length-1-i),t,{'text-anchor':'middle',class:c}))}
  return{svg,H,marks,spot:(x,y)=>{const r=d.rows[Math.floor((y-top)/rh)],v=(x-L)/(W-L-R)*40;if(!r||v<-1||v>41)return null;const m=r.lead.filter(q=>q[0]<=Math.max(0,v)).at(-1)[1],at=Math.round(Math.max(0,Math.min(40,v)));return{x:X(Math.max(0,Math.min(40,v))),y:top+(Math.floor((y-top)/rh)+.5)*rh,t:`${r.label}, ${at} minute${at===1?'':'s'} in: ${m?(m>0?'up ':'down ')+Math.abs(m):'tied'}`}}}}
 if(d.type==='rings'){
  // One ring per team. A full circle is a whole game, and the filled part is how much of it they get.
  const cap=titled(d.xlabel,d.xsmall),n=d.rows.length,under=mini?6:26,foot=mini?0:12+16*cap.length,hs=small?Math.min(18,W/23):22,head=mini||!d.head?0:hs+20,H0=mini?TH:room,big=c=>Math.min(W/c,H0?(H0-foot-head)/Math.ceil(n/c)-under:1e9,170),cols=H0?[3,4,5,6,7,8,9].reduce((a,b)=>big(b)>big(a)+.5?b:a):small?4:6,z=big(cols),rows=Math.ceil(n/cols),H=mini?TH:Math.round(head+rows*(z+under)+foot),cw=Math.min(W/cols,z*1.35),r=z*.41,fat=r*.21,size=Math.max(14,Math.min(20,z*.14));
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);if(head)T(W/2,hs+2,d.head,{'text-anchor':'middle',class:'b',style:`font-size:${hs}px`});
  d.rows.forEach((q,i)=>{const row=Math.floor(i/cols),inRow=row===rows-1?n-row*cols:cols,x=W/2+(i%cols-(inRow-1)/2)*cw,y=head+row*(z+under)+z/2+(mini?3:0),f=Math.min(.9999,q.v/d.full),a=2*Math.PI*f;
   svg.append(s('circle',{cx:x,cy:y,r,fill:'none',stroke:'var(--line)','stroke-width':fat}),s('path',{class:'wave',style:`--i:${i}`,d:`M${x},${y-r}A${r},${r} 0 ${+(f>.5)} 1 ${x+r*Math.sin(a)},${y-r*Math.cos(a)}`,fill:'none',stroke:q.hi?C(1):'#8b8d96','stroke-width':fat}),logo(q.id,x,y,r*1.08));
   if(!mini)T(x,y+r+fat/2+size+1,(d.d?q.v.toFixed(d.d):Math.round(q.v))+' '+d.unit,{'text-anchor':'middle',class:'b',style:`font-size:${size}px`+(q.hi?`;fill:${C(1)}`:'')});marks.push({x,y,t:`${q.label}: ${q.say}`})});
  cap.forEach(([t,c],i)=>T(W/2,H-4-16*(cap.length-1-i),t,{'text-anchor':'middle',class:c}));
  return{svg,H,marks}}
 if(d.type==='cols'){
  const xl=titled(d.x.label,d.x.small),H=mini?TH:room||(small?340:400),yl=titled(d.y.label,d.y.small,H-60-16*xl.length),L=gutter(d.y,5,yl),top=28,bot=(mini?14:14+16*xl.length)+12+(d.years?18:0),n=d.rows.length,step=(W-L-8)/n,w=Math.min(step*.72,56),z=Math.min(step*.94,small?20:d.hang?38:28),lo=Math.min(0,d.y.lo),hi=Math.max(0,d.y.hi),Y=v=>H-bot-(v-lo)/(hi-lo)*(H-bot-top);
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
  for(const v of ticks({...d.y,lo,hi},mini?3:5).filter(v=>Number.isInteger(v)||hi-lo<2)){svg.append(s('line',{x1:L,x2:W,y1:Y(v),y2:Y(v),stroke:v?'var(--line)':'var(--soft)'}));T(L-8,Y(v)+4.5,fmt(d.y,v),{'text-anchor':'end'})}
  d.rows.forEach((r,i)=>{const x=L+8+step*(i+.5)-4,a=Y(Math.max(0,r.v)),b=Y(Math.min(0,r.v));svg.append(s('rect',{class:'rise-up'+(r.v<0?' back':''),style:`--i:${i}`,x:x-w/2,y:a,width:w,height:Math.max(b-a,2),fill:C(r.hi?1:0)}));
   if(r.id&&z>=13){svg.append(logo(r.id,x,r.v<0?b+z/2+3:a-z/2-3,z));if(d.hang)T(x,b+z+18,Math.abs(r.v),{'text-anchor':'middle',class:'b'})}else if(!r.id&&w>44)T(x,r.v<0?b+15:a-6,'not D1',{'text-anchor':'middle',class:'fine'});marks.push({x,y:(a+b)/2,col:step/2,t:`${r.label}: ${r.say||r.show||fmt(d.y,r.v)}`})});
  // One team, a bar for every season: say which season is which along the bottom, and point out this one
  if(d.years){d.rows.forEach((r,i)=>{if((n-1-i)%(mini||small?5:2)===0)T(L+8+step*(i+.5)-4,H-bot+20,'’'+r.year,{'text-anchor':'middle',class:i===n-1&&!mini?'b':null})});
   const r=d.rows.at(-1),x=Math.min(W,L+8+step*(n-.5)-4+w/2);if(!mini)[r.show||fmt(d.y,r.v),'This season'].forEach((t,k)=>T(x,r.v<0?Y(r.v)+18+k*17:Y(r.v)-25+k*17,t,{'text-anchor':'end',class:'b'}))}
  side(yl,top,H-bot);xl.forEach(([t,c],i)=>T(W/2,H-4-16*(xl.length-1-i),t,{'text-anchor':'middle',class:c}));
  return{svg,H,marks}}
 let line=[];const newest=d.x.season&&Math.max(...(d.points||d.series.flatMap(q=>q.pts)).map(p=>p[0])),H=mini?TH:d.type==='faces'&&small?Math.max(room||0,540):room||(small?380:460),grow=small?1:Math.min(1.3,Math.max(1,H/480)),ends=d.type==='lines'&&d.series.length>1&&!d.step,xl=titled(d.x.label,d.x.small||(d.x.season?`${fmt(d.x,newest)} means ${season(newest)}`:'')),yl=titled(d.y.label,d.y.small,H-60-16*xl.length),L=mini?(small?50:54):gutter(d.y,5,yl),R=ends?Math.min(W*.3,Math.max(...d.series.map(q=>q.name.length>18?0:wide(q.name)))+(mini?14:20)):18,zones=(d.corners||[]).map(t=>t||''),oneLine=[0,2].every(i=>wide(zones[i]+zones[i+1])<W-L-R-30),cut=t=>{const w=t.split(' ');if(oneLine||w.length<2)return[t];let k=1;for(let i=1;i<w.length;i++)if(Math.abs(w.slice(0,i).join(' ').length-t.length/2)<Math.abs(w.slice(0,k).join(' ').length-t.length/2))k=i;return[w.slice(0,k).join(' '),w.slice(k).join(' ')]},cs=zones.length&&!mini?(oneLine?22:38):0,heads=d.head&&d.type==='faces'&&!mini?fold(d.head,small?8:10.5,W-8):[],top=14+cs+(heads.length?heads.length*(small?20:24)+12:0),bot=(mini?28:28+16*xl.length)+cs;
 let xs=d.x;if(xs.season){const a=(d.points||d.series.flatMap(q=>q.pts)).map(p=>p[0]);xs={...xs,lo:Math.min(...a)-.6,hi:Math.max(...a)+.6}}
 const X=v=>L+(v-xs.lo)/(xs.hi-xs.lo)*(W-L-R),Y=v=>H-bot-(v-d.y.lo)/(d.y.hi-d.y.lo)*(H-bot-top);
 svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);
 for(const v of ticks(d.y,mini?3:5)){svg.append(s('line',{x1:L,x2:W-R,y1:Y(v),y2:Y(v),stroke:'var(--line)'}));T(L-8,Y(v)+4.5,fmt(d.y,v),{'text-anchor':'end'})}
 const xt=xs.season?Array.from({length:Math.round(xs.hi-xs.lo)},(_,i)=>Math.ceil(xs.lo)+i).filter((v,i,a)=>(a.at(-1)-v)%(mini?5:small?4:2)===0):ticks(xs,small?4:7).filter((v,i,a)=>!mini||a.length<5||i%2===0);
 for(const v of xt)T(X(v),H-bot+20+cs,fmt(xs,v),{'text-anchor':'middle'});
 if(!mini){side(yl,top,H-bot);const mid=L+(W-L-R)/2,w=Math.max(...xl.map(([t])=>t.length))*7.5;xl.forEach(([t,c],i)=>T(w>W-L-R?W/2:mid,H-4-16*(xl.length-1-i),t,{'text-anchor':'middle',class:c}))}
 const boxes=mini?[]:ticks(d.y,5).map(v=>{const w=wide(fmt(d.y,v));return{x:L-8-w,y:Y(v)-9,w,h:18}}),label=(x0,y,t,near=11,force)=>{const w=wide(t)+6;let x=x0,best=null;const put=o=>{boxes.push(o.bx);T(o.x,o.y,t,{'text-anchor':o.a,class:'b name'});return true};for(const[dx,dy,a]of[[near,4,'start'],[-near,4,'end'],[0,near+13,'middle'],[0,-near-3,'middle'],...(t.includes(':')?[[0,near+30,'middle'],[0,near+44,'middle']]:[]),[near,-12,'start'],[-near,-12,'end'],[near,20,'start'],[-near,20,'end']]){if(a==='middle')x=Math.max(w/2+(mini?2:16*yl.length+6),Math.min(W-2-w/2,x0));else x=x0;const bx={x:a==='start'?x+dx:a==='end'?x+dx-w:x-w/2,y:y+dy-13,w,h:17};if(bx.x<(mini?2:16*yl.length+6)||bx.x+w>W-2||bx.y<(mini?16:2)||bx.y+17>H-bot+4)continue;const on=boxes.filter(b=>hit(b,bx)),o={bx,x:x+dx,y:y+dy,a,on};if(!on.length)return put(o);if(force&&on.every(b=>b.dot)&&(!best||on.length<best.on.length))best=o}
  if(!best)return false;for(const b of best.on){b.dot();boxes.splice(boxes.indexOf(b),1)}return put(best)};  // the featured team always gets its name, even if a small logo or two has to turn back into a dot
 if(d.band){const[a,b]=d.band.map(Y);svg.append(s('rect',{x:L,y:Math.max(b,top-8),width:W-L-R,height:a-Math.max(b,top-8),fill:'var(--c2)','fill-opacity':.1}))}
 if(d.zero&&d.y.lo<0&&d.y.hi>0){svg.append(s('line',{x1:L,x2:W-R,y1:Y(0),y2:Y(0),stroke:'var(--ink)','stroke-width':1.5}))}
 if(d.cross){const[a,b]=d.cross;svg.append(s('path',{d:`M${X(a)},${top}V${H-bot}M${L},${Y(b)}H${W-R}`,stroke:'var(--soft)','stroke-opacity':.55,'stroke-width':1.5,fill:'none'}))}
 // Regions: each part of the graph that means something is shaded and named, and they light up one at a time. The featured team's is orange.
 if(cs){const lo=H-bot,up=top-cs,dn=lo+cs,star=(d.points||[]).find(p=>p[3]===1&&p[4]),clamp=v=>Math.max(top,Math.min(lo,v)),shape={};
  if(d.trend){const[m,b]=d.trend,run=Array.from({length:61},(_,i)=>{const v=xs.lo+(xs.hi-xs.lo)*i/60;return`${X(v)},${clamp(Y(m*v+b))}`}).join('L');
   for(const k of[0,1])shape[k]=`M${L},${up}L${run}L${W-R},${up}Z`;for(const k of[2,3])shape[k]=`M${L},${dn}L${run}L${W-R},${dn}Z`}
  else if(d.cross){const x=X(d.cross[0]),y=clamp(Y(d.cross[1]));for(let k=0;k<4;k++)shape[k]=`M${k%2?W-R:L},${k>1?dn:up}H${x}V${y}H${k%2?W-R:L}Z`}
  const home=!star?zones.findLastIndex(t=>t):d.trend?(star[1]>d.trend[0]*star[0]+d.trend[1]?0:2)+(zones[star[1]>d.trend[0]*star[0]+d.trend[1]?1:3]?1:0):(star[0]>d.cross[0]?1:0)+(star[1]>d.cross[1]?0:2);
  let turn=0;zones.map((t,k)=>k).filter(k=>zones[k]&&shape[k]).sort((a,b)=>(a===home)-(b===home)).forEach(k=>{const hot=k===home,e=k%2,low=k>1,rows=cut(zones[k]),w=Math.max(...rows.map(wide)),g=s('g',{class:'zone'+(hot?' hot':''),style:`--z:${turn++}`},s('path',{d:shape[k]}));svg.append(g);
   rows.forEach((r,n)=>{const e2=s('text',{x:e?W-R-9:L+9,y:(low?lo+16:up+16)+n*16,class:'where','text-anchor':e?'end':'start'});e2.textContent=r;g.append(e2)});boxes.push({x:e?W-R-9-w:L+9,y:low?lo:up,w,h:cs})})}
 if(d.trend){const[m,b]=d.trend,pts=[];for(let i=0;i<=60;i++){const v=xs.lo+(xs.hi-xs.lo)*i/60,w=m*v+b;if(w>=d.y.lo&&w<=d.y.hi)pts.push([X(v),Y(w)])}if(pts.length)svg.append(s('path',{d:'M'+pts.map(p=>p.join()).join('L'),stroke:'var(--soft)','stroke-width':1.5,'stroke-dasharray':'6 4',fill:'none'}));line=pts}
 if(d.mark){svg.append(s('line',{x1:X(d.mark.x),x2:X(d.mark.x),y1:top,y2:H-bot,stroke:C(1),'stroke-width':2}));boxes.push({x:X(d.mark.x)-3,y:top,w:6,h:H-bot-top});label(X(d.mark.x),top+14,d.mark.text+' now',8)}
 if(d.type==='faces'){
  // Players' photos. Ones that would cover each other get nudged apart, just enough to see both.
  heads.forEach((t,i)=>T(W/2,(small?18:22)+i*(small?20:24),t,{'text-anchor':'middle',class:'b',style:`font-size:${small?16:20}px`}));
  // The corners: everyone with the same total sits on one diagonal, so the most and the least each get a shaded corner
  const [least10,most10]=d.ends10,x1=xs.hi,x0=xs.lo,y1=d.y.hi,y0=d.y.lo,rect=[[x0,y0],[x1,y0],[x1,y1],[x0,y1]],notes=[];
  const corner=(c,sign)=>rect.flatMap((p,i)=>{const q=rect[(i+1)%4],a=(p[0]+p[1]-c)*sign,b=(q[0]+q[1]-c)*sign,out=a>=0?[p]:[];if(a*b<0){const f=a/(a-b);out.push([p[0]+(q[0]-p[0])*f,p[1]+(q[1]-p[1])*f])}return out});
  for(const[c,sign,color]of[[most10,1,1],[least10,-1,0]])svg.append(s('path',{d:'M'+corner(c,sign).map(p=>`${X(p[0])},${Y(p[1])}`).join('L')+'Z',fill:C(color),'fill-opacity':color?.1:.16}));
  if(!mini){const lo=Math.max(x0,y0,least10/2),hi=Math.min(x1,y1);svg.append(s('path',{d:`M${X(lo)},${Y(lo)}L${X(hi)},${Y(hi)}`,stroke:'var(--soft)','stroke-width':1.5,'stroke-dasharray':'6 4',fill:'none'}));
   const note=(x,y,t,end,c)=>{T(x,y,t,{class:c,'text-anchor':end?'end':'start'});const w=wide(t);notes.push({x:end?x-w:x,y:y-13,w,h:18})};
   note(W-R-8,top+18,'Top 10%',true,'b');note(L+8,H-bot-9,'Bottom 10%',false,'b');
   const rows=d.sides[0].split(' than '),lines=[rows[0],'than '+rows[1]],w=Math.max(...lines.map(wide)),vx=x0+(8+w)/(W-L-R)*(x1-x0),y=Math.max(top+14,Y(most10-vx)+16);lines.forEach((t,i)=>note(L+8,y+i*16,t,false,'where'));
   d.sides[1].split(' than ').forEach((t,i)=>note(W-R-6,H-bot-24+i*16,i?'than '+t:t,true,'where'))}
  const z=mini?30:small?Math.min(42,W*.125):Math.min(55,H*.094),big=z*(mini?1.15:1.22),nameH=mini?0:17;
  const block=p=>{const q=p.hi?big:z,x=X(p.x),y=Y(p.y);return{p,x,y,z:q,w:mini?q*.8:Math.max(q,wide(p.name)+(small?5:0))+4,x0:x,y0:y}},pics=d.points.filter(p=>p.face),at=[];
  // Every name goes right under its own photo. One that would cover another takes the closest open spot on its own side of the line.
  // Nobody crosses into or out of a shaded corner. It tries many orders and keeps the one that moves everybody the least.
  const near=pics.slice(0,d.must).map(block),clear=(o,x,y,p,set=at)=>set.every(a=>Math.abs(a.x-x)>=(a.w+o.w)/2+p||Math.abs(a.y-y)>=(mini?.8:1)*(a.z+o.z)/2+nameH+p),inside=(o,x,y)=>x>=L+o.w/2&&x<=W-2-o.w/2&&y>=top+(mini?0:14)+o.z/2&&y<=H-bot-o.z/2-nameH-(mini?0:4)&&!notes.some(q=>hit(q,{x:x-o.w/2,y:y-o.z/2,w:o.w,h:o.z+nameH}));
  const spot=(o,far,set,pad=0)=>{const gap=o.p.y-o.p.x,sum=o.p.x+o.p.y,m0=(d.y.hi-d.y.lo)/(H-bot-top),m1=(xs.hi-xs.lo)/(W-L-R);
   for(let r=0;r<=far;r+=2.5)for(let k=0,m=r?Math.max(8,Math.ceil(r*1.2)):1;k<m;k++){const dx=r*Math.cos(k/m*6.2832),dy=r*Math.sin(k/m*6.2832),x=o.x0+dx,y=o.y0+dy;
    if(inside(o,x,y)&&clear(o,x,y,pad,set)&&(Math.abs(gap)<.5||(gap-dy*m0-dx*m1)*gap>0)&&d.ends10.every(c=>(sum-c)*(sum+dx*m1-dy*m0-c)>=0))return{...o,x,y,r}}};
  let seed=7,least=1e12;const roll=()=>(seed=seed*16807%2147483647)/2147483647;
  for(let go=0;go<(mini?6:60);go++){const order=near.map((o,n)=>({o,n,k:go?o.p.hi?-1:roll():n})).sort((a,b)=>a.k-b.k),set=[];let cost=0;
   for(const{o}of order){const f=spot(o,z*3,set);if(f){set.push(f);cost+=f.r**2}else cost+=1e6;if(cost>=least)break}
   if(cost<least){least=cost;at.splice(0,at.length,...set)}}
  // A few more get a photo where there's clear room for it. The rest are dots.
  for(const p of pics.slice(d.must)){if(at.length>=(small||mini?13:16))break;const f=spot(block(p),z*.7,at,mini?4:small?2:5);if(f)at.push(f)}
  const shown=new Set(at.map(o=>o.p)),strips=Array.from({length:24},(_,i)=>s('g',{class:'wave',style:`--i:${i}`}));svg.append(...strips);
  for(const p of d.points)if(!shown.has(p)){const x=X(p.x),y=Y(p.y);strips[Math.max(0,Math.min(23,Math.floor((x-L)/(W-L-R)*24)))].append(s('circle',{cx:x,cy:y,r:mini?2.4:small?3:4.2,fill:C(0),'fill-opacity':.45}));marks.push({x,y,t:p.say,w:1})}
  svg.dataset.moved=at.map(o=>`${o.p.name} ${Math.round(Math.hypot(o.x-o.x0,o.y-o.y0))}`).filter(x=>!/ 0$/.test(x)).join(', ')+' / '+Math.round(z);
  const tag=Math.random().toString(36).slice(2,8);
  at.sort((a,b)=>(a.p.hi||0)-(b.p.hi||0)).forEach(({p,x,y,z},i)=>{const k=z/205,id=`f${tag}${i}`,photo=s('image',{href:`faces/${p.face}.webp`,x:x-175*k,y:y-z/2-2*k,width:350*k,height:254*k});
   svg.append(s('g',{class:'wave',style:`--i:${i*3}`},s('defs',{},s('clipPath',{id},s('circle',{cx:x,cy:y,r:z/2}))),s('circle',{cx:x,cy:y,r:z/2,fill:'#f1f1f3'}),s('g',{'clip-path':`url(#${id})`},photo),s('circle',{cx:x,cy:y,r:z/2,fill:'none',stroke:p.hi?C(1):'#b9bbc2','stroke-width':p.hi?(mini?2.5:4):mini?1:1.75}),
    mini?null:s('circle',{cx:x+z*.37,cy:y+z*.35,r:z*.23,fill:'#fff',stroke:'#dcdde1'}),mini?null:logo(p.id,x+z*.37,y+z*.35,z*.34)));
   boxes.push({x:x-z/2,y:y-z/2,w:z,h:z});marks.push({x,y,t:p.say,face:z/2,g:svg.lastChild,half:Math.max(z,wide(p.name))/2,low:z/2+nameH})});
  if(!mini)for(const{p,x,y,z}of at)T(x,y+z/2+14,p.name,{'text-anchor':'middle',class:'b name'});
 }else if(d.type==='dots'){
  const stars=d.points.filter(p=>p[3]===1),faces=d.points.some(p=>p[6]),rank=p=>(p[3]===1?6:p[6]?4:p[3])+(p[4]?.5:0),P=[...d.points].sort((a,b)=>rank(a)-rank(b)),many=P.length>150,big=p=>p[4]&&p[3]===1&&stars.length<4;
  // Logos that would sit on top of each other turn back into dots (point at one and it still says the team)
  const size=p=>big(p)?(mini?26:d.trend?(small?25:32*grow):small?38:48*grow):mini?15:small?21:28*grow,placed=[],shown=new Set();for(const p of [...P].reverse()){if(!p[6])continue;const x=X(p[0]),y=Y(p[1]),z=size(p);if(p[3]===0&&placed.some(o=>Math.hypot(o.x-x,o.y-y)<(o.z+z)*.42))continue;shown.add(p);placed.push({x,y,z})}
  let gapAt=null;const lead=stars.find(p=>p[4]);if(lead&&d.trend&&!mini){const x=X(lead[0]),y=Y(d.trend[0]*lead[0]+d.trend[1]),dir=Math.sign(Y(lead[1])-y),a=y+3*dir,b=Y(lead[1])-dir*((lead[6]?size(lead)/2+5:8)+5);
   if((b-a)*dir>7){svg.append(s('path',{class:'off',d:`M${x-6},${a}h12M${x},${a}V${b}M${x-6},${b}h12`,style:d.gap?'stroke:var(--c1);stroke-width:2.25':''}));boxes.push({x:x-7,y:Math.min(a,b)-1,w:14,h:Math.abs(b-a)+2,gap:1});
    if(d.gap)gapAt=[x,a,b]}}
  const strips=[],strip=x=>strips[Math.max(0,Math.min(23,Math.floor((x-L)/(W-L-R)*24)))]||svg;if(!mini)for(let i=0;i<24;i++){strips.push(s('g',{class:'wave',style:`--i:${i}`}));svg.append(strips[i])}
  for(const p of P){const g=p[3]===0,x=X(p[0]),y=Y(p[1]);let r=g?(many||faces?3.6:4.6):p[4]?8:6,turn=null;
   if(shown.has(p)){const z=size(p);r=z/2;const g=logo(p[6],x,y,z,p[3]);if(big(p))svg.append(s('g',{class:'star'},s('circle',{cx:x,cy:y,r:r+(mini?3:5),fill:'#fff',stroke:C(1),'stroke-width':mini?2:3}),g));else svg.append(g);if(big(p))r+=5;else if(p[3]===0)turn=()=>g.replaceWith(s('circle',{cx:x,cy:y,r:3.6,fill:C(0),'fill-opacity':.35}))}
   else (g?strip(x):svg).append(s('circle',{class:g?null:p[4]?'star':'pt',cx:x,cy:y,r,fill:C(p[3]),'fill-opacity':g?(faces?.35:.6):1,stroke:g?null:'var(--bg)','stroke-width':g?null:2}));
   if(!g||shown.has(p))boxes.push({x:x-r,y:y-r,w:2*r,h:2*r,dot:turn});marks.push({x,y,t:xs.season&&!p[6]?`${p[2]}: ${p[1]}${d.y.unit||''}`:p[2],w:g&&!p[6]?1:0})}
  // How far apart they are, on a tag that sits right on the bracket. If the bracket is too short for that, the tag hooks onto its side.
  // It goes in the clearest spot, and a small logo in the way turns back into a dot.
  if(gapAt){const[x,a,b]=gapAt,lo=Math.min(a,b),hi=Math.max(a,b),spots=[];let best=null;for(const say of[d.gap+(d.gapword??' points'),d.gapword==='%'?d.gap+'%':d.gap]){const w=wide(say)+16,h=22;
    for(const f of[.5,.58,.42,.66,.34]){const y=lo+(hi-lo)*f-h/2;if(y-lo>=7&&hi-y-h>=7)spots.push({x:x-w/2,y,w,h,say,cost:Math.abs(f-.5)})}
    for(const left of[false,true])spots.push({x:left?x-14-w:x+14,y:(lo+hi)/2-h/2,w,h,say,left,side:true,cost:5+(left?1:0)})}
   for(const o of spots){if(o.x<L||o.x+o.w>W-1)continue;const on=boxes.filter(q=>!q.gap&&hit(q,{x:o.x-3,y:o.y,w:o.w+6,h:o.h})),n=on.length*10+(o.say===d.gap?3:0)+o.cost;if(!best||n<best.n)best={n,o,on}}
   if(best){const{o,on}=best,mid=o.y+o.h/2;for(const q of on)if(q.dot){q.dot();boxes.splice(boxes.indexOf(q),1)}boxes.push(o);
    svg.append(s('g',{class:'name'},o.side?s('path',{d:`M${x},${mid}H${o.left?o.x+o.w:o.x}`,stroke:C(1),'stroke-width':2.25}):null,s('rect',{x:o.x,y:o.y,width:o.w,height:o.h,rx:o.h/2,fill:'#fff',stroke:C(1),'stroke-width':2.25}),s('text',{class:'b',x:o.x+o.w/2,y:mid+5,'text-anchor':'middle',style:'stroke:none'},o.say)))}}
  for(const p of [...P].reverse().filter(p=>p[4]&&!mini&&(!p[6]||shown.has(p)))){const near=p[6]?(big(p)?size(p)/2+(small?9:10):small?14:14*grow+4):12,t=p[5]||p[2];label(X(p[0]),Y(p[1]),t,near)||label(X(p[0]),Y(p[1]),t.split(':')[0],near)||big(p)&&label(X(p[0]),Y(p[1]),t.split(':')[0],near,true)}
  // what the dashed line means, written along it where the fewest dots are in the way
  if(d.linename&&!mini&&line.length){const w=wide(d.linename),up=d.trend[0]<0;let best=null;for(let k=0;k<line.length;k+=3){const[x,y]=line[k],b={x:x+6,y:up?y-24:y+6,w,h:18};if(b.x+w>W-R||b.y<top||b.y+18>H-bot||boxes.some(o=>hit(o,b)))continue;const n=P.filter(p=>hit({x:X(p[0])-4,y:Y(p[1])-4,w:8,h:8},b)).length+k/100;if(!best||n<best.n)best={n,b}}
   if(best){boxes.push(best.b);T(best.b.x,best.b.y+14,d.linename,{class:'where on'})}}
 }else{
  const endY=[],starts=[];for(const q of [...d.series].sort((a,b)=>(a.color===1?3:a.color)-(b.color===1?3:b.color))){
   let run=[],runs=[run],last=null;for(const p of q.pts){if(xs.season&&last!=null&&p[0]-last>1){run=[];runs.push(run)}run.push(p);last=p[0]}
   for(const a of runs)svg.append(s('path',{d:'M'+a.map(p=>`${X(p[0])},${Y(p[1])}`).join('L'),fill:'none',class:'ln',pathLength:1,stroke:C(q.color),'stroke-width':d.step?(mini?2:2.5):q.color===1?(mini?3:4):q.color?3:2,'stroke-linejoin':'round','stroke-linecap':'round'}));
   for(const p of q.pts){if(!mini&&!d.step&&(q.color===1||q.pts.length<2))svg.append(s('circle',{class:'pt',cx:X(p[0]),cy:Y(p[1]),r:4.5,fill:C(q.color),stroke:'var(--bg)','stroke-width':1.5}));marks.push({x:X(p[0]),y:Y(p[1]),t:`${q.name}, ${xs.season?season(p[0]):xs.neg?-p[0]+' min left':fmt(xs,p[0])}: ${p[1]}${d.y.unit||''}${p[2]?` (${p[2]})`:''}`,w:q.color?0:1})}
   const e=q.pts.at(-1);if(ends&&q.name.length<=18)endY.push({y:Y(e[1]),x:X(e[0]),n:q.name,b:q.color>0});
   // say where the coloured lines start, so the story reads without hovering
   const f=q.pts[0];if(!mini&&ends&&q.color&&d.y.unit==='%'){const t=Math.round(f[1])+'%',w=wide(t)+10,x=Math.max(X(f[0]),L+w/2),end=x+w/2-4,
     over=Math.min(...q.pts.map((z,i)=>{const n=q.pts[i-1];return X(z[0])<=end?Y(z[1]):n&&X(n[0])<end?Y(n[1])+(Y(z[1])-Y(n[1]))*(end-X(n[0]))/(X(z[0])-X(n[0])):1e9})),b={x:x-w/2,y:over-31,w,h:19};  // clear of its own line, even when that climbs right away
    if(!boxes.some(o=>hit(o,b))&&!d.series.some(o=>o!==q&&o.pts.some(z=>Math.abs(X(z[0])-X(f[0]))<w&&Y(z[1])>b.y-4&&Y(z[1])<b.y+b.h+4))){boxes.push(b);starts.push(T(x,over-15,t,{'text-anchor':'middle',class:'b num'}))}}}
  if(starts.length<d.series.filter(q=>q.color).length)starts.forEach(e=>e.remove());
  endY.sort((a,b)=>a.y-b.y);for(let i=1;i<endY.length;i++)endY[i].y=Math.max(endY[i].y,endY[i-1].y+16);
  for(const e of endY)T(e.x+11,e.y+4.5,e.n,e.b?{class:'b'}:{});
  // In a game with both teams' scores, the note goes wherever it covers the least of the lines
  if(d.step&&!mini)for(const[x,t]of d.callouts||[]){const p=d.series.at(-1).pts.find(p=>p[0]===x);if(!p)continue;const w=wide(t)+6,spots=[-12,24].flatMap(dy=>[0,-w/2+14,w/2-14].map(dx=>({x:Math.max(L+w/2,Math.min(X(x)+dx,W-R-w/2)),y:Y(p[1])+dy})));
   const covers=o=>d.series.reduce((n,q)=>n+q.pts.slice(1).filter((b,i)=>{const a=q.pts[i],x1=X(a[0]),x2=X(b[0]),y1=Math.min(Y(a[1]),Y(b[1])),y2=Math.max(Y(a[1]),Y(b[1]));return x2>o.x-w/2-3&&x1<o.x+w/2+3&&y2>o.y-14&&y1<o.y+4}).length,0);
   const o=spots.reduce((a,b)=>covers(b)<covers(a)?b:a);T(o.x,o.y,t,{'text-anchor':'middle',class:'b'})}
  for(const[x,t]of mini||d.step?[]:d.callouts||[]){const p=d.series.at(-1).pts.find(p=>p[0]===x);if(p){boxes.push({x:X(x)-5,y:Y(p[1])-5,w:10,h:10});const v=d.series.at(-1).pts.map(q=>q[1]),i=d.series.at(-1).pts.indexOf(p),low=p[1]<=Math.min(...v)||i===v.length-1&&v[i-1]>v[i]||!i&&v[1]>v[0],w=wide(t)+6,y=Y(p[1])+(low?21:-12);T(Math.min(X(x),W-R-w/2+8),y,t,{'text-anchor':'middle',class:'b'})}}
 }
 return{svg,H,marks,line:d.type==='lines'&&{X,Y,top,bot:H-bot,span:xs.hi-xs.lo,
  at:v=>xs.season?season(v):xs.neg?-v+(v===-1?' minute left':' minutes left'):`${xs.label}: ${fmt(xs,v)}`}}}

function legend(d){if(d.type==='court'||d.type==='strips')return h('ul',{className:'key'},...d.legend.map((n,i)=>{const k=h('i');k.style.background=['var(--c2)','#d0d0d0','var(--c1)'][i];return h('li',{},k,n)}));
 const items=d.type==='pairs'?d.names.map((n,i)=>[n,i+1]):d.type==='dots'&&d.legend?d.legend.map((n,i)=>[n,d.points.some(p=>p[3]===i)?i:null]).filter(q=>q[1]!=null):d.type==='lines'&&(d.step&&d.series.length>1||d.series.some(q=>q.name.length>18))?d.series.map(q=>[q.name,q.color]).sort((a,b)=>d.step?b[1]-a[1]:0):[];
 return items.length>1||d.type==='pairs'?h('ul',{className:'key'},...items.map(([n,c])=>{const i=h('i');i.style.background=C(c);return h('li',{},i,n)})):null}
window.chart=(d,title,mini,fill)=>{const plot=h('div',{className:'plot'+(mini?'':' full')}),tip=h('div',{className:'tip',hidden:true}),key=mini?null:legend(d);let now,w0,guide,thumb=false,held=false,timer,from;
 const paint=()=>{const w=Math.round(plot.clientWidth);if(!w||w===w0)return;if(w0)plot.classList.add('still');w0=w;now=draw(d,w,mini,fill&&fill(plot.getBoundingClientRect().top+scrollY));guide=null;now.svg.setAttribute('aria-label',title||'Chart');plot.replaceChildren(now.svg,tip);tip.hidden=true};
 const gone=()=>{tip.hidden=true;plot.style.cursor='';guide?.remove();guide=null};
 // On line charts, show every line's number at the spot you point to
 const along=(x,y)=>{const g=now.line;let v=null,best=1e9;for(const q of d.series)for(const p of q.pts){const r=Math.abs(g.X(p[0])-x);if(r<best){best=r;v=p[0]}}if(best>60)return gone();
  const got=d.series.map(q=>{const p=q.pts.reduce((a,b)=>Math.abs(b[0]-v)<Math.abs(a[0]-v)?b:a);return Math.abs(p[0]-v)<=g.span*.03?{q,p}:null}).filter(Boolean).sort((a,b)=>b.p[1]-a.p[1]),cx=g.X(v);
  guide?.remove();guide=s('g',{},s('line',{x1:cx,x2:cx,y1:g.top,y2:g.bot,stroke:'var(--soft)','stroke-width':1}),...got.map(({q,p})=>s('circle',{cx:g.X(p[0]),cy:g.Y(p[1]),r:6,fill:C(q.color),stroke:'var(--bg)','stroke-width':2.5})));now.svg.append(guide);
  tip.hidden=false;tip.replaceChildren(h('b',{},g.at(v)),...got.map(({q,p})=>{const i=h('i');i.style.background=C(q.color);return h('span',{},i,h('em',{},q.name),h('strong',{},d.y.plus?fmt(d.y,p[1]):p[1]+(d.y.unit||'')),p[2]?h('small',{},p[2]):'')}));
  const b=plot.clientWidth,tw=tip.offsetWidth;tip.style.left=(cx+18+tw<b?cx+18:Math.max(0,cx-18-tw))+'px';tip.style.top=Math.max(0,Math.min(y-30,now.H-tip.offsetHeight-40))+'px'};
 // A photo and the name under it are one big button, so a dot next to it can't get in the way
 const onFace=(k,x,y)=>{const far=Math.hypot(k.x-x,k.y-y),on=pad=>Math.abs(k.x-x)<=k.half+pad&&y>=k.y-k.face-pad&&y<=k.y+k.low+pad;return on(0)?far-2000:on(thumb?7:4)?far-1000:far-k.face};
 const move=e=>{if(!now)return;const b=plot.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top;if(now.line)return along(x,y);let m=null,best=1e9;for(const k of now.marks){const r=k.face?onFace(k,x,y):k.col?(Math.abs(k.x-x)<=k.col?Math.abs(k.x-x):1e9):k.row?(Math.abs(k.y-y)<=k.row?Math.abs(k.y-y):1e9):Math.hypot(k.x-x,k.y-y)+(k.w||0)*4;if(r<best){best=r;m=k}}
  if(now.spot){m=now.spot(x,y);best=0}
  if(!m||best>(m.row||m.col||34))return gone();tip.hidden=false;tip.textContent=m.t;guide?.remove();guide=m.row||m.col?null:s('circle',{cx:m.x,cy:m.y,r:m.face?m.face+2:10,fill:'none',stroke:'var(--ink)','stroke-width':m.face?3:2});if(m.face)m.g.insertBefore(guide,m.g.children[4]);else if(guide)now.svg.append(guide);const tw=tip.offsetWidth;tip.style.left=Math.max(0,Math.min(m.x-tw/2,b.width-tw))+'px';plot.style.cursor=m.face?'pointer':'';const up=m.y-tip.offsetHeight-(m.face?m.face+9:thumb?30:14);tip.style.top=(up<(thumb||m.face?-70:0)?m.y+(m.low||0)+14:up)+'px'};  // a thumb covers more, so the box sits higher
 new IntersectionObserver((e,o)=>{if(e.some(x=>x.isIntersecting)){o.disconnect();Promise.resolve(window.curtain).then(()=>plot.classList.add('play'))}},{threshold:.2}).observe(plot);  // builds itself once you can see it
 // With a mouse, point at a dot. On a phone, tap one and its box stays until you tap somewhere else. Or hold for a moment
 // and slide your thumb from dot to dot: the page stays still while you do. A normal swipe still scrolls and shows nothing.
 if(!mini){const touch=e=>e.pointerType!=='mouse',away=e=>{if(!plot.isConnected)return document.removeEventListener('pointerdown',away);if(!plot.contains(e.target))gone()};
  plot.onpointerdown=e=>{thumb=touch(e);if(!thumb)return move(e);held=false;from=[e.clientX,e.clientY];clearTimeout(timer);timer=setTimeout(()=>{held=true;move(e)},180)};
  plot.onpointermove=e=>{if(!touch(e)){thumb=false;return move(e)}if(held)return move(e);if(from&&Math.hypot(e.clientX-from[0],e.clientY-from[1])>10)clearTimeout(timer)};
  plot.onpointerup=e=>{if(!touch(e))return;clearTimeout(timer);if(held||from&&Math.hypot(e.clientX-from[0],e.clientY-from[1])<=10)move(e);held=false;from=null};
  plot.onpointercancel=()=>{clearTimeout(timer);held=false;from=null};plot.onpointerleave=e=>{if(!touch(e))gone()};
  plot.addEventListener('touchmove',e=>{if(held&&e.cancelable)e.preventDefault()},{passive:false});
  plot.oncontextmenu=e=>{if(thumb)e.preventDefault()};document.addEventListener('pointerdown',away)}new ResizeObserver(paint).observe(plot);
 return h('div',{},...(key?[key]:[]),plot)};
}
