// The pages: today's trend, the data behind it, past trends, about. Each trend is one JSON file in data/trends.
{
const COMMENTS='cbbproj-76bec';   // Firebase project id. Empty = no comment box.
const $=i=>document.getElementById(i),el=(t,p={},...k)=>{const e=document.createElement(t);Object.assign(e,p);e.append(...k.flat().filter(x=>x!=null));return e};
const js=u=>fetch('data/trends/'+u,{cache:'no-cache'}).then(r=>{if(!r.ok)throw 0;return r.json()}),date=(d,o)=>new Date(d+'T12:00').toLocaleDateString('en-US',o);
const long=d=>date(d,{weekday:'long',month:'long',day:'numeric',year:'numeric'}),short=d=>date(d,{month:'long',day:'numeric',year:'numeric'});let job=0;
const nb=s=>s.split(/(\S*\w-\w\S*)/).map((x,i)=>i%2&&x.length<18?el('span',{className:'nb'},x):x); // keep "5-point" on one line
const linked=s=>s.split(/(https?:\/\/\S+)/).flatMap((x,i)=>i%2?[el('a',{href:x},'see it here')]:nb(x));
const show=(top,main=[])=>{$('top').replaceChildren(...top.filter(x=>x!=null));$('main').replaceChildren(...main.filter(x=>x!=null))};

// Every section on the site: its name on the left, what's in it on the right
const sec=(name,...k)=>el('section',{className:'sec'},el('div',{},typeof name==='string'?el('h2',{},name):name),el('div',{},...k));

// ---- the data page: a walk from the raw games to today's finding
// What we did, then the math with the real numbers, then the answer, then the chart it all adds up to.
const lineOf=([label,left,ans],big)=>el('p',{className:'eq'+(big?' big':'')},label?el('span',{className:'lab'},label):null,el('span',{},left+'\u00a0='),el('b',{},ans));
const didOf=t=>sec('What we did',el('ol',{className:'nums'},t.how.map(x=>el('li',{},el('p',{},linked(x))))));
// Splits the math into the steps and the last one, the answer. When the last step has no numbers of its own, the step before it joins in.
const split=t=>{const m=t.math||[],steps=m.filter(s=>!s.end),end=m.find(s=>s.end);if(!end)return{steps};if(end.eq.length)return{steps,say:[end.say],eq:end.eq};
 const p=steps.at(-1);return p?.eq.length===1?{steps:steps.slice(0,-1),say:[p.say,end.say],eq:p.eq}:{steps,say:[end.say],eq:p?.eq.slice(-1)||[]}};
const total=/^(All|Together)/i;
const mathOf=t=>{const{steps:m}=split(t);return m.length?sec('The math',el('ol',{className:'nums steps'},m.map(s=>el('li',{},el('p',{},nb(s.say)),el('div',{className:'eqs'},s.eq.map((q,i)=>lineOf(q,s.eq.length===1||i===s.eq.length-1&&total.test(q[0]||'')))))))):null};
const answerOf=t=>{const{say,eq=[]}=split(t),last=eq.at(-1);if(!last)return null;const n=el('strong',{},last[2]);countUp(n,last[2]);
 return sec('The answer',el('div',{className:'answer'},el('div',{className:'total'},last[0]&&!total.test(last[0])?el('span',{},last[0]):null,n,el('em',{},last[1])),el('div',{className:'why'},say.map(x=>el('p',{},nb(x))),eq.length>1?el('div',{className:'eqs'},eq.slice(0,-1).map(q=>lineOf(q))):null)))};
// The answer counts up when you scroll to it, and always lands on the exact text
function countUp(node,text){const m=text.match(/^([^\d]*)([\d,]*\.?\d+)(.*)$/);if(!m||matchMedia('(prefers-reduced-motion:reduce)').matches)return;const goal=+m[2].replace(/,/g,''),d=(m[2].split('.')[1]||'').length;
 new IntersectionObserver((e,o)=>{if(!e.some(x=>x.isIntersecting))return;o.disconnect();const t0=performance.now(),tick=now=>{const k=Math.min((now-t0)/900,1),v=goal*(1-(1-k)**3);node.textContent=k<1?m[1]+v.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})+m[3]:text;if(k<1)requestAnimationFrame(tick)};requestAnimationFrame(tick)},{threshold:.6}).observe(node)}
const proofOf=t=>t.proof?el('div',{className:'proof'},el('h3',{},t.proof.title),el('p',{},nb(t.proof.text)),chart(t.proof.chart,t.proof.title)):null;
const rowsOf=t=>sec('Every number',el('details',{},el('summary',{},'Show the full tables'),proofOf(t),...tables(t.tables),t.file?el('div',{className:'data'},el('h3',{},'Every row we used'),el('p',{className:'note'},t.file.about),el('a',{className:'go',href:'data/trends/'+t.file.name,download:t.file.name},'Download the full data')):null),el('p',{className:'note',style:'margin-top:14px'},'Includes games through '+short(t.through)+'.'));
function csv(t){const q=v=>v==null?'':/[",\n]/.test(v)?`"${String(v).replace(/"/g,'""')}"`:v;return'\ufeff'+[t.cols,...t.rows].map(r=>r.map(q).join(',')).join('\n')}
function save(name,text){const a=el('a',{href:URL.createObjectURL(new Blob([text],{type:'text/csv'})),download:name.replace(/[^\w]+/g,'-').toLowerCase()+'.csv'});a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5e3)}
// Tables: a bar inside the column that matters, tap a heading to sort, first 10 rows until you ask for more.
// Tables with the same columns share one spot, with tabs to switch.
const KEY=['Midrange %','Threes tried','Made the change','Chance to win an even game','Home team won','Champion’s minutes from transfers'],DULL=/^(Rank|Games|Teams|Players|Player pairs|Season|Date|Box score|Minutes)$/;
const num=v=>typeof v==='number'?v:typeof v==='string'&&/^[+−-]?[\d,.]+%?$/.test(v)?parseFloat(v.replace('−','-').replace(/,/g,'')):null;
function tableOf(set){let t=set[0],sort=null,open=false;const box=el('div',{className:'data'});
 const paint=()=>{const {cols,rows}=t,every=(i,f)=>rows.every(r=>r[i]==null||f(r[i])),nums=cols.map((c,i)=>every(i,v=>num(v)!=null)&&rows.some(r=>r[i]!=null)),dec=cols.map((c,i)=>rows.some(r=>typeof r[i]==='number'&&r[i]%1));
  let key=cols.findIndex((c,i)=>KEY.includes(c)&&nums[i]);if(key<0)key=cols.findLastIndex((c,i)=>nums[i]&&!DULL.test(c));
  const vals=key<0?[]:rows.map(r=>num(r[key])||0),lo=Math.min(0,...vals),hi=Math.max(0,...vals),span=hi-lo||1;
  const word=(v,i)=>v==null?'':/^https?:/.test(v)?el('a',{href:v},'Box score'):dec[i]&&typeof v==='number'?v.toFixed(1).replace('-','−'):typeof v==='number'&&v>=1e3?v.toLocaleString('en-US'):String(v);
  const cell=(v,i)=>{if(i!==key||v==null)return word(v,i);const n=num(v),b=el('i');b.style.left=(Math.min(n,0)-lo)/span*100+'%';b.style.width=Math.max(Math.abs(n)/span*100,1)+'%';return el('div',{className:'bar'},el('span',{},b),el('b',{},word(v,i)))};
  const can=(c,i)=>nums[i]||every(i,v=>!/^https?:/.test(v))&&!/^(Date|Result)$/.test(c);
  let order=rows.map((r,k)=>k);if(sort)order.sort((a,b)=>{const x=rows[a][sort.i],y=rows[b][sort.i];if(x==null||y==null)return(x==null)-(y==null);return sort.d*(nums[sort.i]?num(x)-num(y):String(x).localeCompare(String(y),'en',{numeric:true}))});
  const many=rows.length>14&&!open,shown=many?order.slice(0,10):order;
  const head=(c,i)=>{const on=sort?.i===i,th=el('th',{className:(nums[i]?'':'t')+(i===key?' big':'')},can(c,i)?el('button',{onclick:()=>{sort=on?(sort.n===2?null:{i,d:-sort.d,n:2}):{i,d:nums[i]&&c!=='Rank'?-1:1,n:1};paint();box.querySelectorAll('th')[i].firstChild.focus()}},c,on?el('span',{ariaHidden:'true'},sort.d<0?' ↓':' ↑'):null):c);if(on)th.setAttribute('aria-sort',sort.d<0?'descending':'ascending');return th};
  box.replaceChildren(...[set.length>1?el('div',{className:'tabs'},set.map(x=>{const b=el('button',{onclick:()=>{t=x;sort=null;open=false;paint();box.querySelectorAll('.tabs button')[set.indexOf(x)].focus()}},x.title);b.setAttribute('aria-pressed',x===t);return b})):null,
   el('div',{className:'head'},el('h3',{},t.title),el('button',{className:'quiet',onclick:()=>save(t.title,csv(t))},'Download')),t.note?el('p',{className:'note'},nb(t.note)):null,
   el('div',{className:'scroll',tabIndex:0},el('table',{},el('thead',{},el('tr',{},cols.map(head))),el('tbody',{},shown.map(k=>el('tr',{className:t.hi.includes(k)?'me':''},rows[k].map((v,i)=>el('td',{className:(nums[i]?'':'t')+(i===key?' big':'')},cell(v,i)))))))),
   rows.length>14?el('button',{className:'all',onclick:()=>{open=!open;paint();if(!open)box.scrollIntoView()}},many?`Show all ${rows.length}`:'Show fewer'):null].filter(Boolean))};
 paint();return box}
const tables=all=>{const sets=[];for(const t of all){const s=sets.at(-1);s&&s[0].cols.join()===t.cols.join()&&s.length<6?s.push(t):sets.push([t])}return sets.map(tableOf)};

// ---- sharing
function shareButton(t){const url=new URL(`t/${t.date}/`,document.baseURI).href,b=el('button',{className:'share'},navigator.share?'Share':'Copy link');
 b.onclick=async()=>{if(navigator.share){try{await navigator.share({title:t.title,url})}catch{}return}
  try{await navigator.clipboard.writeText(url);b.textContent='Link copied'}catch{prompt('Copy this link:',url)}setTimeout(()=>b.textContent='Copy link',2500)};return b}

// ---- comments: one line until someone taps it, and the two newest until someone asks for all of them.
// Kept in a small free Firebase database. comments.rules says what's allowed in.
function comments({date:day}){if(!COMMENTS)return null;const db=`projects/${COMMENTS}/databases/(default)/documents`,post=(what,body)=>fetch(`https://firestore.googleapis.com/v1/${db}:${what}`,{method:'POST',body:JSON.stringify(body)}).then(r=>{if(!r.ok)throw 0;return r.json()});
 const list=el('ul',{className:'said'}),empty=el('p',{className:'note',hidden:true}),say=el('p',{className:'note',role:'status'}),send=el('button',{type:'submit',className:'main'},'Post');
 const num=el('span',{className:'c-count'}),SHOW=2,rest=el('button',{type:'button',className:'quiet',hidden:true,onclick:()=>{list.classList.add('all');rest.hidden=true}}),count=n=>{total+=n;num.textContent=total||'';rest.textContent=`Show all ${total}`;rest.hidden=total<=SHOW||list.classList.contains('all')};let total=0;
 const add=(name,text,at,first)=>{const li=el('li',{},el('i',{ariaHidden:'true'},name[0].toUpperCase()),el('div',{},el('b',{},name),el('time',{},at.toLocaleDateString('en-US',{month:'short',day:'numeric'})),el('p',{},text)));count(1);first?list.prepend(li):list.append(li);empty.hidden=true};
 const name=el('input',{id:'c-name',placeholder:'Name',ariaLabel:'Name',maxLength:40,required:true,autocomplete:'nickname'}),email=el('input',{id:'c-email',placeholder:'Email (stays private)',ariaLabel:'Email, only Will sees this',type:'email',maxLength:200,required:true,autocomplete:'email'}),text=el('textarea',{id:'c-text',rows:1,placeholder:'Add a comment',onfocus:()=>form.classList.add('open'),ariaLabel:'Your comment on this trend',maxLength:1000,required:true}),trap=el('input',{className:'hp',tabIndex:-1,autocomplete:'off',ariaHidden:'true'});try{name.value=localStorage.name||'';email.value=localStorage.email||''}catch{}
 const form=el('form',{onsubmit:async e=>{e.preventDefault();const n=name.value.trim(),t=text.value.trim(),m=email.value.trim();if(!n||!t||!m||trap.value)return;if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(m)){say.textContent='That email doesn’t look right.';return}
  if(/https?:\/\/|www\./i.test(n+' '+t)){say.textContent='Links aren’t allowed. Take it out and try again.';return}
  send.disabled=true;say.textContent='';try{const f=v=>({stringValue:v});const id=crypto.randomUUID(),doc=(where,fields)=>({update:{name:`${db}/${where}/${id}`,fields},updateTransforms:[{fieldPath:'at',setToServerValue:'REQUEST_TIME'}],currentDocument:{exists:false}}),c=doc('comments',{day:f(day),name:f(n),text:f(t)});
   // the email goes in its own private folder. If the database rules are still the old ones, post without it.
   await post('commit',{writes:[c,doc('emails',{email:f(m)})]}).catch(()=>post('commit',{writes:[c]}));add(n,t,new Date(),true);text.value='';form.classList.remove('open');say.textContent='Posted.';try{localStorage.name=n;localStorage.email=m}catch{}}catch{say.textContent='That didn’t post. Try again in a minute.'}send.disabled=false}},
  el('div',{className:'write'},text,el('div',{className:'who'},name,email,send)),trap,say);
 post('runQuery',{structuredQuery:{from:[{collectionId:'comments'}],where:{fieldFilter:{field:{fieldPath:'day'},op:'EQUAL',value:{stringValue:day}}},limit:300}}).then(r=>{const c=r.filter(x=>x.document).map(x=>x.document.fields).sort((a,b)=>a.at.timestampValue<b.at.timestampValue?1:-1);c.forEach(f=>add(f.name.stringValue,f.text.stringValue,new Date(f.at.timestampValue)));if(!c.length)text.placeholder='Be the first to comment'}).catch(()=>{empty.hidden=false;empty.textContent='Comments didn’t load.'});
 const box=sec('',form,empty,list,rest);box.id='comments';box.firstChild.replaceChildren(el('h2',{},'Comments on this trend',num),el('p',{className:'note about-this'},short(day)));return box}

// ---- pages
const mini=d=>{const box=el('div',{className:'mini'});new IntersectionObserver((e,o)=>{if(!e.some(x=>x.isIntersecting))return;o.disconnect();js(d.date+'.json').then(t=>box.append(chart(t.chart,t.title,true))).catch(()=>{})},{rootMargin:'300px'}).observe(box);return box};
const wall=days=>el('div',{className:'wall'},days.map(d=>el('a',{href:`t/${d.date}/`},mini(d),el('h3',{},nb(d.title)),el('span',{},long(d.date)))));
// Past trends, 12 at a time. Remembers how far you got, so going back lands in the same place.
const pages=days=>{let n=12;try{n=+sessionStorage.seen||12}catch(e){}const box=el('div',{}),more=el('button',{type:'button',onclick:()=>{const at=n;n+=12;try{sessionStorage.seen=n}catch(e){}paint();box.querySelectorAll('.wall a')[at]?.focus({preventScroll:true})}},'Show more'),
 paint=()=>{box.replaceChildren(wall(days.slice(0,n)));if(n<days.length)box.append(el('p',{className:'more'},more))};paint();return box};
async function route(){const me=++job,h=location.hash,m=h.match(/^#(data|card|graph)?-?(\d{4}-\d\d-\d\d)?$/)||[],kind=/^#(about|credits)$/.test(h)?'about':h==='#past'?'past':m[1]||'today';
 for(const[i,k]of[['t','today'],['d','data'],['p','past'],['a','about']]){const a=$('nav-'+i),on=k===kind;a.className=on?'on':'';on?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current')}
 document.body.dataset.page=kind;$('menu').close();if(h!=='#credits')scrollTo(0,0);
 if(kind==='about'){document.title='About · Hoopothesis';show([$('about-top').content.cloneNode(true)],[$('about').content.cloneNode(true)]);if(h==='#credits')$('credits').scrollIntoView();return}
 try{const all=await js('index.json');if(me!==job)return;
  if(kind==='past'){document.title='Past trends · Hoopothesis';return show([el('h1',{},'Past trends'),el('p',{className:'say'},'A new one every morning. Newest first.')],[pages([...all].reverse())])}
  const want=m[2]||(kind==='today'&&document.documentElement.dataset.day),f=all.findIndex(x=>x.date===want),i=f<0?all.length-1:f,last=i===all.length-1,t=await js(all[i].date+'.json');if(me!==job)return;
  $('nav-d').href='#data'+(last?'':'-'+t.date);document.title=t.title+' · Hoopothesis';
  const go=(j,k=kind)=>k==='data'?'#data'+(j===all.length-1?'':'-'+all[j].date):j===all.length-1?'#':`t/${all[j].date}/`,step=(j,text)=>all[j]?el('a',{href:go(j)},text):null;
  const steps=[step(i-1,'← Previous'),step(i+1,'Next →')].filter(Boolean),turn=el('nav',{},steps);turn.setAttribute('aria-label','Other days');
  const head=[el('div',{className:'day'},el('b',{},'Trend of the day'),el('span',{},long(t.date)),steps.length?turn:null),el('h1',{},nb(t.title)),el('p',{className:'say'},nb(t.text))],pic=()=>el('div',{className:'chart'},chart(t.chart,t.title));
  if(kind==='data')return show(head,[didOf(t),mathOf(t),answerOf(t),sec('The chart',pic(),t.note?el('p',{className:'note'},nb(t.note)):null,el('p',{className:'row',style:'margin-top:20px'},el('a',{className:'go',href:go(i,'today')},'Back to the trend'))),rowsOf(t)]);
  // Just the graph, for the picture in the daily post on X. Short charts get blown up to fill it.
  if(kind==='graph'){document.body.className='card graph';const p=el('div',{className:'panel'},chart(t.chart,t.title));show([p]);return requestAnimationFrame(function go(){const s=p.querySelector('svg');if(!s)return requestAnimationFrame(go);const tall=()=>+p.querySelector('svg').getAttribute('height')+(p.querySelector('.key')?.offsetHeight||0),z=Math.min(1.8,Math.max(1.35,612/tall()));p.style.zoom=z;setTimeout(()=>{const s=p.querySelector('svg'),over=tall()-612/z;if(over>0){s.style.height=s.getAttribute('height')-over+'px';s.style.width='100%'}document.body.dataset.ready=1},300)})}
  if(kind==='card'){document.body.className='card';const n=t.title.length;show([el('div',{className:'hero'},el('div',{},el('h1',{style:`font-size:${n>62?44:n>42?52:62}px`},nb(t.title))),el('div',{className:'panel'},chart(t.chart,t.title)))]);if((t.chart.rows||[]).length>8){const q=document.querySelector('.panel').style;q.zoom=1;q.height='490px'}return fit()}
  show([...head,pic(),el('div',{className:'foot'},el('p',{className:'note'},nb(t.note||'')),el('p',{className:'row'},el('a',{className:'go main',href:go(i,'data')},'See the data'),shareButton(t),all[i].img?el('a',{className:'go',href:`data/trends/${t.date}.png`,download:`hoopothesis-${t.date}.png`},'Save image'):null))],
   [comments(t),all.length>1?el('section',{className:'sec wide'},el('div',{className:'head'},el('h2',{},'More trends'),el('a',{href:'#past'},'See them all')),wall(all.filter(d=>d.date!==t.date).slice(-3).reverse())):null]);
 }catch(e){if(me===job)show([el('p',{},'Today’s trend didn’t load. Try again in a minute.')])}}
// Shrink tall charts so they fit the share picture
function fit(){requestAnimationFrame(()=>{const s=document.querySelector('.plot svg');if(!s)return fit();const room=(document.querySelector('.panel').style.zoom?450:360)-(document.querySelector('.key')?.offsetHeight||0);if(+s.getAttribute('height')>room){s.style.height=room+'px';s.style.width='100%'}document.body.dataset.ready=1})}
// ---- the side menu. Esc, the X, a tap outside it, or picking a page all close it.
{const m=$('menu');$('menu-open').onclick=()=>m.showModal();m.onclick=e=>{if(e.target===m||e.target.closest('.shut,a'))m.close()}}
addEventListener('hashchange',route);route();
}
// The newsletter sign-up. It starts as a small line at the top. After 30 seconds the big one drops down over the page, once
// each time the site is opened or reloaded. "Not now" goes back to the small line. Signing up makes it say thanks and hides
// all of it for good. Set NEWSLETTER to false to hide it.
const NEWSLETTER=true,JOIN_AFTER=30;
(()=>{const f=document.getElementById('join'),slim=document.getElementById('slim');if(!f)return;const say=f.querySelector('p'),b=f.querySelector('.go'),box=f.querySelector('input'),get=k=>{try{return localStorage[k]}catch(e){}},set=(k,v)=>{try{localStorage[k]=v}catch(e){}};
 const joined=()=>document.documentElement.classList.add('joined');if(get('joined')||!NEWSLETTER||/^#(card|graph)/.test(location.hash))return joined();
 slim.hidden=false;new IntersectionObserver(([e])=>document.documentElement.classList.toggle('slim-on',e.isIntersecting)).observe(slim);  // one sign-up button at a time
 const calm=matchMedia('(prefers-reduced-motion:reduce)').matches||!f.animate,slide=(from,to,then)=>{if(calm)return then?.();f.style.overflow='hidden';f.animate([{height:from+'px'},{height:to+'px'}],{duration:560,easing:'cubic-bezier(.3,.9,.25,1)'}).finished.catch(()=>{}).then(()=>{f.style.overflow='';then?.()})};
 // Drops past where it belongs, bounces back, and the words and the button pop in behind it
 const open=()=>{due(-1);if(!f.hidden)return;f.hidden=false;if(calm)return;const h=f.offsetHeight;f.style.overflow='hidden';
  f.animate([{height:'0px',easing:'cubic-bezier(.2,.7,.3,1)'},{height:h*1.16+'px',offset:.42,easing:'ease-in-out'},{height:h*.95+'px',offset:.64,easing:'ease-in-out'},{height:h*1.03+'px',offset:.82,easing:'ease-in-out'},{height:h+'px'}],{duration:900}).finished.catch(()=>{}).then(()=>f.style.overflow='');
  [...f.querySelectorAll('label b,label span,.ask,.later')].forEach((e,i)=>e.animate([{opacity:0,transform:'translateY(-34px) scale(.92)'},{opacity:1,transform:'translateY(5px) scale(1.02)',offset:.65},{opacity:1,transform:'none'}],{duration:520,delay:180+i*90,easing:'ease-out',fill:'backwards'}));
  b.animate([{transform:'none'},{transform:`scale(${innerWidth<600?1.05:1.12}) rotate(${innerWidth<600?-1:-2}deg)`},{transform:'scale(.97) rotate(.5deg)'},{transform:'none'}],{duration:520,delay:1150,easing:'ease-in-out'})},close=()=>slide(f.offsetHeight,0,()=>f.hidden=true);
 // Clicking from one page of the site to another keeps the same 30 seconds going. It waits if someone is typing or looking at another tab.
 const inside=document.referrer.startsWith(location.origin+'/')&&performance.getEntriesByType('navigation')[0]?.type==='navigate';
 function due(at){try{if(at)sessionStorage.join=at;return+sessionStorage.join}catch(e){return at}}
 const at=inside&&due()||due(Date.now()+JOIN_AFTER*1e3),wait=ms=>setTimeout(()=>{if(due()===-1||!f.hidden||get('joined'))return;document.hidden||document.activeElement?.matches('input,textarea')||document.querySelector('dialog[open]')?wait(3e3):open()},ms);
 if(at>0)wait(Math.max(at-Date.now(),2e3));
 window.openJoin=()=>{open();box.focus({preventScroll:true})};
 f.querySelector('.later').onclick=close;addEventListener('keydown',e=>{if(e.key==='Escape'&&!f.hidden)close()});
 f.onsubmit=async e=>{e.preventDefault();const email=box.value.trim(),db='projects/cbbproj-76bec/databases/(default)/documents';let ok=false;say.hidden=true;b.disabled=true;
  if(/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email))try{ok=(await fetch(`https://firestore.googleapis.com/v1/${db}:commit`,{method:'POST',body:JSON.stringify({writes:[{update:{name:`${db}/subscribers/${crypto.randomUUID()}`,fields:{email:{stringValue:email}}},updateTransforms:[{fieldPath:'at',setToServerValue:'REQUEST_TIME'}],currentDocument:{exists:false}}]})})).ok}catch(e){}
  b.disabled=false;say.hidden=false;say.textContent=ok?'You’re in. The next one lands around 7 AM Eastern.':'That didn’t go through. Check your email address and try again.';
  if(ok){set('joined',1);joined();f.classList.add('done');setTimeout(close,2600)}}})();
