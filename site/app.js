// The pages: today's stat, how we got it, past stats, about. Each stat is one JSON file in data/trends.
{
const COMMENTS='cbbproj-76bec';   // Firebase project id. Empty = no comment box.
const $=i=>document.getElementById(i),el=(t,p={},...k)=>{const e=document.createElement(t);Object.assign(e,p);e.append(...k.flat().filter(x=>x!=null));return e};
const js=u=>fetch('data/trends/'+u,{cache:'no-cache'}).then(r=>{if(!r.ok)throw 0;return r.json()}),date=(d,o)=>new Date(d+'T12:00').toLocaleDateString('en-US',o);
const short=d=>date(d,{month:'long',day:'numeric',year:'numeric'}),day=d=>date(d,{weekday:'long',month:'long',day:'numeric'}),plainDay=d=>date(d,{month:'long',day:'numeric'});let job=0;
const nb=s=>s.split(/(\S*\w-\w\S*)/).map((x,i)=>i%2&&x.length<18?el('span',{className:'nb'},x):x); // keep "5-point" on one line
const linked=s=>s.split(/(https?:\/\/\S+)/).flatMap((x,i)=>i%2?[el('a',{href:x},'see it here')]:nb(x));
// The write-up, broken up so it's easy to take in: the main point big, then one line for each thing after it, with the numbers in bold.
const sentences=s=>{const out=[];let glue=false;  // a question stays with its setup, and a tiny sentence rides with the one after it
 for(const x of s.split(/(?<=[.?!”])\s+(?=[A-Z0-9“])/)){const last=out.at(-1),ask=/\?$/.test(x);if(last&&(glue||ask&&out.length===1&&last.length<60||/\b(St|Jr|Sr|Mr|Dr|vs|No)\.$/.test(last)))out[out.length-1]+=' '+x;else out.push(x);
  glue=out.length===1?ask&&out[0]===x&&x.length<60:!/\d/.test(out.at(-1))&&out.at(-1).length<40}
 if(glue&&out.length>2){const x=out.pop();out[out.length-1]+=' '+x}return out};
const MONTH=/(January|February|March|April|May|June|July|August|September|October|November|December) $/,YEAR=/^(19|20)\d\d(-\d\d)?$/;
// Only the numbers that carry the line: percents if it has any, then decimals, then places like 3rd, then the rest. Three at most.
const NUM=/(?<![\w’.-])[+−]?\d[\d,]*(?:\.\d+)?(?: of \d[\d,]*(?![\d%.])|(?:-\d+)?(?:%|st|nd|rd|th)?(?:-[a-z]+)?)/g,rank=n=>/%$/.test(n)?4:/\./.test(n)?3:/(st|nd|rd|th)(-|$)/.test(n)?2:/-(point|minute|second)/.test(n)?0:1;
const bold=s=>{let all=[...s.matchAll(NUM)].map(m=>({at:m.index,n:m[0].replace(/,$/,'')})).filter(({at,n})=>!(YEAR.test(n)||MONTH.test(s.slice(0,at))||/top $/.test(s.slice(0,at))||/^ (best|or more)/.test(s.slice(at+n.length))||/^ minutes? (left|to go)|^ seconds/.test(s.slice(at+n.length))||n==='100'&&/^ (shots|possessions|trips)/.test(s.slice(at+3))));
 const top=Math.max(...all.map(x=>rank(x.n)));all=all.filter(x=>rank(x.n)===top).slice(0,3);let at=0;return[...all.flatMap(x=>{const a=nb(s.slice(at,x.at));at=x.at+x.n.length;return[...a,el('b',{},x.n)]}),...nb(s.slice(at))]};
const story=(s,note)=>{const[first,...rest]=s.includes('\n')?s.split('\n'):sentences(s);return el('div',{className:'story'},el('p',{className:'lead'},nb(first)),rest.length?el('ul',{className:'points'},rest.map(x=>el('li',{},bold(x)))):null,note?el('p',{className:'note'},nb(note)):null)};
// ---- motion. Things slide in the first time you scroll to them, and big numbers count up. Off for people who ask for less motion.
const calm=matchMedia('(prefers-reduced-motion:reduce)').matches||!('IntersectionObserver'in window),seen=(e,then)=>new IntersectionObserver((x,o)=>{if(x.some(y=>y.isIntersecting)){o.disconnect();then()}},{rootMargin:'0px 0px -40px 0px'}).observe(e);
const rise=(list,step=70)=>{if(!calm)[...list].forEach((e,i)=>{e.classList.add('rise');seen(e,()=>{e.style.transitionDelay=i%4*step+'ms';e.classList.add('in')})})};
const countUp=(e,text)=>{e.textContent=text;const m=text.match(/^(\D*)([\d,]+(?:\.(\d+))?)(.*)$/);if(calm||!m)return e;const to=+m[2].replace(/,/g,''),d=(m[3]||'').length,put=v=>e.textContent=m[1]+v.toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})+m[4];
 e.style.minWidth=text.length*.56+'em';put(0);seen(e,()=>Promise.resolve(window.curtain).then(()=>{const t0=performance.now(),tick=t=>{const k=Math.min(1,Math.max(0,(t-t0)/1100)),z=1-(1-k)**3;if(k<1){put(to*z);requestAnimationFrame(tick)}else e.textContent=text};requestAnimationFrame(tick)}));return e};
const show=(top,main=[])=>{$('top').replaceChildren(...top.filter(x=>x!=null));$('main').replaceChildren(...main.filter(x=>x!=null));rise(document.querySelectorAll('.points li,.steps>li,.fold,.about section>*,#main .wall a'))};

// Every section on the site: its name, then what's in it
const sec=(name,...k)=>el('section',{className:'sec'},el('h2',{},name),...k);
// Today's graph fills whatever is left of the first screen. A stat that makes two points gets two graphs.
const fill=top=>{const phone=innerWidth<600;return Math.round(Math.max(phone?380:420,Math.min(phone?540:700,innerHeight-top-(phone?14:26))))};
const graph=(c,title,again)=>el('div',{className:'chart'+(again?' again':'')},again?el('h2',{},title):null,c.read?el('p',{className:'read'},nb(c.read)):null,chart(c,title,false,again?null:fill));

// ---- the data page: a walk from the raw games to today's finding
// What we did, then the math with the real numbers, then the answer, then the chart it all adds up to.
const lineOf=([label,left,ans])=>el('p',{className:'eq'},label?el('span',{className:'lab'},label):null,el('span',{},left+'\u00a0='),el('b',{},ans));
const fold=(name,...k)=>el('details',{className:'fold'},el('summary',{},name),el('div',{className:'in'},...k));
const didOf=t=>fold('Where the numbers come from',el('ol',{className:'nums'},t.how.map(x=>el('li',{},el('p',{},linked(x))))),t.note?el('p',{className:'note'},nb(t.note)):null,el('p',{className:'note'},'Includes games through '+short(t.through)+'.'));
// Splits the math into the steps and the last one, the answer. When the last step has no numbers of its own, the step before it joins in.
const split=t=>{const m=t.math||[],steps=m.filter(s=>!s.end),end=m.find(s=>s.end);if(!end)return{steps};if(end.eq.length)return{steps,say:[end.say],eq:end.eq};
 const p=steps.at(-1);return p?.eq.length===1?{steps:steps.slice(0,-1),say:[p.say,end.say],eq:p.eq}:{steps,say:[end.say],eq:p?.eq.slice(-1)||[]}};
const total=/^(All|Together)/i;
const mathOf=t=>{const{steps:m}=split(t);return m.length?sec('How we got there',el('ol',{className:'nums steps'},m.map(s=>el('li',{},el('p',{},nb(s.say)),el('div',{className:'eqs'},s.eq.map(lineOf)))))):null};
const answerOf=t=>{const{say,eq=[]}=split(t),last=eq.at(-1);if(!last)return null;
 return el('section',{className:'sec'},el('div',{className:'answer'},el('div',{className:'total'},last[0]&&!total.test(last[0])?el('span',{},last[0]):null,el('strong',{},countUp(el('span',{}),last[2])),el('em',{},'='+'\u00a0'+last[1])),el('div',{className:'why'},say.map(x=>el('p',{},nb(x))),eq.length>1?el('div',{className:'eqs'},eq.slice(0,-1).map(lineOf)):null)))};
const proofOf=t=>t.proof?el('div',{className:'proof'},el('h3',{},t.proof.title),el('p',{},nb(t.proof.text)),t.proof.chart.read?el('p',{className:'read'},nb(t.proof.chart.read)):null,chart(t.proof.chart,t.proof.title)):null;
const rowsOf=t=>fold('Every number',proofOf(t),...tables(t.tables),t.file?el('div',{className:'data'},el('h3',{},'Every row we used'),el('p',{className:'note'},t.file.about),el('a',{className:'go',href:'data/trends/'+t.file.name,download:t.file.name},'Download the full data')):null);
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
function shareButton(t){const url=new URL(`t/${t.date}/`,document.baseURI).href,label=el('span',{},'Share'),b=el('button',{type:'button',className:'share',innerHTML:'<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.200" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3M7.500 7.500 12 3l4.500 4.500M5 12v8h14v-8"/></svg>'});b.append(label);
 b.onclick=async()=>{if(navigator.share){try{await navigator.share({title:t.title,url})}catch{}return}
  try{await navigator.clipboard.writeText(url);label.textContent='Link copied'}catch{prompt('Copy this link:',url)}setTimeout(()=>label.textContent='Share',2500)};return b}

// ---- comments: one line until someone taps it, and the two newest until someone asks for all of them.
// Kept in a small free Firebase database. comments.rules says what's allowed in.
// "Today at 6:42 PM", in the reader's own time zone. Point at it for the full date.
const when=at=>{const days=Math.round((new Date().setHours(0,0,0,0)-new Date(at).setHours(0,0,0,0))/864e5),time=at.toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'});return Date.now()-at<6e4?'Just now':(days<=0?'Today':days===1?'Yesterday':at.toLocaleDateString('en-US',{month:'short',day:'numeric',...(at.getFullYear()!==new Date().getFullYear()?{year:'numeric'}:{})}))+' at '+time};
// Everyone gets a circle with their first letter. The same name always gets the same color.
const face=name=>{const i=el('i',{className:'face',ariaHidden:'true'},[...name.trim()][0]?.toUpperCase()||'?');i.style.background=['#1f6fb5','#c2480a','#6d5bd0','#2d7a4d','#444'][[...name.trim().toLowerCase()].reduce((n,c)=>n*31+c.codePointAt(0)>>>0,7)%5];return i};
function comments({date:on}){if(!COMMENTS)return null;const db=`projects/${COMMENTS}/databases/(default)/documents`,post=(what,body)=>fetch(`https://firestore.googleapis.com/v1/${db}:${what}`,{method:'POST',body:JSON.stringify(body)}).then(r=>{if(!r.ok)throw 0;return r.json()});
 const list=el('ul',{className:'said'}),empty=el('p',{className:'note',hidden:true}),say=el('p',{className:'note',role:'status'}),send=el('button',{type:'submit',className:'main'},'Post');
 const SHOW=2,rest=el('button',{type:'button',className:'quiet',hidden:true,onclick:()=>{list.classList.add('all');rest.hidden=true}}),count=n=>{total+=n;rest.textContent=`Show all ${total}`;rest.hidden=total<=SHOW||list.classList.contains('all')};let total=0;
 const add=(name,text,at,mail,first)=>{const li=el('li',{className:first?'new':''},face(name),el('div',{className:'bubble'},el('b',{},name),mail?el('span',{className:'mail'},mail):null,el('time',{dateTime:at.toISOString(),title:at.toLocaleString('en-US',{dateStyle:'full',timeStyle:'short'})},when(at)),el('p',{},text)));count(1);first?list.prepend(li):list.append(li);empty.hidden=true};
 const name=el('input',{id:'c-name',placeholder:'Name',ariaLabel:'Name',maxLength:40,required:true,autocomplete:'nickname'}),email=el('input',{id:'c-email',placeholder:'Email (public)',ariaLabel:'Email, shown next to your comment',type:'email',maxLength:200,required:true,autocomplete:'email'}),text=el('textarea',{id:'c-text',rows:1,placeholder:'Add a comment',onfocus:()=>form.classList.add('open'),ariaLabel:'Your comment on this stat',maxLength:1000,required:true}),trap=el('input',{className:'hp',tabIndex:-1,autocomplete:'off',ariaHidden:'true'});try{name.value=localStorage.name||'';email.value=localStorage.shownEmail||''}catch{}
 const form=el('form',{onsubmit:async e=>{e.preventDefault();const n=name.value.trim(),t=text.value.trim(),m=email.value.trim();if(!n||!t||!m||trap.value)return;if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(m)){say.textContent='That email doesn’t look right.';return}
  if(/https?:\/\/|www\./i.test(n+' '+t)){say.textContent='Links aren’t allowed. Take it out and try again.';return}
  send.disabled=true;say.textContent='';try{const f=v=>({stringValue:v});const id=crypto.randomUUID(),doc=(where,fields)=>({update:{name:`${db}/${where}/${id}`,fields},updateTransforms:[{fieldPath:'at',setToServerValue:'REQUEST_TIME'}],currentDocument:{exists:false}}),c=mail=>doc('comments',{day:f(on),name:f(n),text:f(t),...mail});
   // The email is shown with the comment. People who commented before this were told theirs was private, so those stay hidden.
   // If the database rules don't allow a shown email, the comment still posts without it.
   const mine=doc('emails',{email:f(m)}),shown=await post('commit',{writes:[c({email:f(m)}),mine]}).then(()=>m,()=>post('commit',{writes:[c(),mine]}).then(()=>null));add(n,t,new Date(),shown,true);text.value='';form.classList.remove('open');say.textContent='Posted.';try{localStorage.name=n;localStorage.shownEmail=m}catch{}}catch{say.textContent='That didn’t post. Try again in a minute.'}send.disabled=false}},
  el('div',{className:'write'},text,el('div',{className:'who'},name,email,send)),el('p',{className:'note seen'},'Your name and email show up next to your comment.'),trap,say);
 post('runQuery',{structuredQuery:{from:[{collectionId:'comments'}],where:{fieldFilter:{field:{fieldPath:'day'},op:'EQUAL',value:{stringValue:on}}},limit:300}}).then(r=>{const c=r.filter(x=>x.document).map(x=>x.document.fields).sort((a,b)=>a.at.timestampValue<b.at.timestampValue?1:-1);c.forEach(f=>add(f.name.stringValue,f.text.stringValue,new Date(f.at.timestampValue),f.email?.stringValue));if(!c.length)text.placeholder='Be the first to comment'}).catch(()=>{empty.hidden=false;empty.textContent='Comments didn’t load.'});
 const box=el('section',{className:'talk',id:'comments'},el('div',{},el('h2',{},`Comments on the ${plainDay(on)} stat`),form),el('div',{className:'thread'},empty,list,rest));return box}

// ---- pages
const mini=(d,tall)=>{const box=el('div',{className:'mini',style:`height:${tall}px`});new IntersectionObserver((e,o)=>{if(!e.some(x=>x.isIntersecting))return;o.disconnect();js(d.date+'.json').then(t=>box.append(chart(t.chart,t.title,tall))).catch(()=>{})},{rootMargin:'300px'}).observe(box);return box};
const wall=(days,tall=250)=>el('div',{className:'wall'},days.map(d=>el('a',{href:`t/${d.date}/`},el('span',{},day(d.date)),el('h3',{},nb(d.title)),mini(d,tall))));
// Past stats, 12 at a time. Remembers how far you got, so going back lands in the same place.
const pages=days=>{let n=12;try{n=+sessionStorage.seen||12}catch(e){}const box=el('div',{}),more=el('button',{type:'button',onclick:()=>{const at=n;n+=12;try{sessionStorage.seen=n}catch(e){}paint();box.querySelectorAll('.wall a')[at]?.focus({preventScroll:true})}},'Show more'),
 paint=()=>{box.replaceChildren(wall(days.slice(0,n)));if(n<days.length)box.append(el('p',{className:'more'},more))};paint();return box};
async function route(){const me=++job,h=location.hash,m=h.match(/^#(data|card|graph2?|both|mail2?)?-?(\d{4}-\d\d-\d\d)?$/)||[],kind=/^#(about|credits)$/.test(h)?'about':h==='#past'?'past':m[1]||'today';
 for(const[i,k]of[['t','today'],['d','data'],['p','past'],['a','about']]){const a=$('nav-'+i),on=k===kind;a.className=on?'on':'';on?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current')}
 document.body.dataset.page=kind;$('menu').close();if(h!=='#credits')scrollTo(0,0);
 if(kind==='about'){document.title='About · Hoopothesis';show([$('about').content.cloneNode(true)],[$('used').content.cloneNode(true)]);if(h==='#credits')$('credits').scrollIntoView();return}
 try{const all=await js('index.json');if(me!==job)return;
  if(kind==='past'){document.title='Past stats · Hoopothesis';return show([el('h1',{},'Past stats')],[pages([...all].reverse())])}
  const want=m[2]||(kind==='today'&&document.documentElement.dataset.day),f=all.findIndex(x=>x.date===want),i=f<0?all.length-1:f,last=i===all.length-1,t=await js(all[i].date+'.json');if(me!==job)return;
  $('nav-d').href='#data'+(last?'':'-'+t.date);document.title=t.title+' · Hoopothesis';
  const go=(j,k=kind)=>k==='data'?'#data'+(j===all.length-1?'':'-'+all[j].date):j===all.length-1?'#':`t/${all[j].date}/`;
  const head=[el('div',{className:'day'},el('b',{},'Stat of the day'),el('span',{},innerWidth<600?date(t.date,{weekday:'short',month:'short',day:'numeric'}):day(t.date)),kind==='today'?shareButton(t):null),el('h1',{},nb(t.title))],text=story(t.text,t.note),
   next=last?null:el('div',{className:'next'},el('p',{},`This was the ${plainDay(t.date)} stat.`),el('a',{href:'#'},'See today’s'));
  if(kind==='data')return show(head,[answerOf(t),mathOf(t),el('section',{className:'sec folds'},didOf(t),rowsOf(t)),el('p',{className:'row'},el('a',{className:'go',href:go(i,'today')},'Back to the graph'))]);
  // The graph the way a phone shows it, blown up, for the top of the email. Its height goes on the page so the picture fits it exactly.
  if(/^mail2?$/.test(kind)){document.body.className='card mail';const p=el('div',{className:'panel'},chart(kind==='mail'?t.chart:t.more[0].chart,t.title));show([p]);return requestAnimationFrame(function go(){if(!p.querySelector('svg'))return requestAnimationFrame(go);document.body.dataset.tall=Math.ceil($('top').getBoundingClientRect().height)})}
  // Just the graph, for the daily post on X, blown up to fill the picture. A day with two gets both in one tall picture (#both),
  // because X trims the sides off pictures that sit next to each other.
  if(/^(graph2?|both)$/.test(kind)){const cs=kind==='both'?[t.chart,t.more[0].chart]:[kind==='graph'?t.chart:t.more[0].chart],room=kind==='both'?1350:612;document.body.className='card graph '+kind;
   const ps=cs.map((c,i)=>el('div',{className:'panel'},i?el('h2',{},t.more[0].title):null,chart(c,t.title)));show(ps);return requestAnimationFrame(function go(){if(ps.some(p=>!p.querySelector('svg')))return requestAnimationFrame(go);
    const svg=p=>p.querySelector('svg'),tall=p=>+svg(p).getAttribute('height')+[...p.querySelectorAll('h2,.key')].reduce((n,e)=>n+e.offsetHeight,0);
    const all=()=>ps.reduce((n,p)=>n+tall(p),0),z=Math.min(1.8,Math.max(1.35,room/all())),big=ps.reduce((a,b)=>tall(b)>tall(a)?b:a);for(const p of ps)p.style.zoom=z;
    setTimeout(()=>{const s=svg(big),over=all()-room/z;if(over>0){s.style.height=s.getAttribute('height')-over+'px';s.style.width='100%'}document.body.dataset.ready=1},300)})}
  if(kind==='card'){document.body.className='card';const n=t.title.length;show([el('div',{className:'hero'},el('div',{},el('h1',{style:`font-size:${n>62?37:n>42?43:52}px`},nb(t.title))),el('div',{className:'panel'},chart(t.chart,t.title)))]);if((t.chart.rows||[]).length>8){const q=document.querySelector('.panel').style;q.zoom=1;q.height='490px'}return fit()}
  // The headline, then the graph. Everything else comes after it.
  show([...head,graph(t.chart,t.title),text,...(t.more||[]).map(m=>graph(m.chart,m.title,true)),next],
   [comments(t),el('a',{className:'maker',href:'#about'},el('img',{src:'photos/welsh-ryan.jpg',alt:'',width:150,height:150,loading:'lazy'}),el('span',{},el('b',{},'I’m Will, a freshman at Duke.'),el('span',{},'This is me at a Northwestern game as a kid.'),el('u',{},'About me')))]);
 }catch(e){if(me===job)show([el('p',{},'Today’s stat didn’t load. Try again in a minute.')])}}
// Shrink tall charts so they fit the share picture
function fit(){requestAnimationFrame(()=>{const s=document.querySelector('.plot svg');if(!s)return fit();const room=(document.querySelector('.panel').style.zoom?450:360)-(document.querySelector('.key')?.offsetHeight||0);if(+s.getAttribute('height')>room){s.style.height=room+'px';s.style.width='100%'}document.body.dataset.ready=1})}
// ---- the side menu. Esc, the X, a tap outside it, or picking a page all close it.
{const m=$('menu');$('menu-open').onclick=()=>{m.showModal();m.focus()};m.onclick=e=>{if(e.target===m||e.target.closest('.shut,a'))m.close()}}
addEventListener('hashchange',route);route();
}
// The newsletter sign-up. It starts as a small line at the top. After 30 seconds the big one drops down over the page, once
// each time the site is opened or reloaded. "Not now" goes back to the small line. Signing up makes it say thanks and hides
// all of it for good. Set NEWSLETTER to false to hide it.
const NEWSLETTER=true,JOIN_AFTER=30;
const make=(tag,o={},...kids)=>{const e=Object.assign(document.createElement(tag),o);e.append(...kids);return e};
(()=>{const f=document.getElementById('join'),slim=document.getElementById('slim');if(!f)return;const say=f.querySelector('p'),b=f.querySelector('.go'),box=f.querySelector('input'),get=k=>{try{return localStorage[k]}catch(e){}},set=(k,v)=>{try{localStorage[k]=v}catch(e){}};
 const joined=()=>document.documentElement.classList.add('joined');
 // Someone who came from the email is on the list already, whichever browser this is. Then take the tag off, so a link they copy is clean.
 const from=new URL(location.href);if(from.searchParams.get('from')==='email'){set('joined',1);from.searchParams.delete('from');history.replaceState(null,'',from)}
 if(get('joined')||!NEWSLETTER||/^#(card|graph|both|mail)/.test(location.hash))return joined();
 slim.hidden=false;new IntersectionObserver(([e])=>document.documentElement.classList.toggle('slim-on',e.isIntersecting)).observe(slim);  // one sign-up button at a time
 const calm=matchMedia('(prefers-reduced-motion:reduce)').matches||!f.animate,slide=(from,to,then)=>{if(calm)return then?.();f.style.overflow='hidden';f.animate([{height:from+'px'},{height:to+'px'}],{duration:560,easing:'cubic-bezier(.3,.9,.25,1)'}).finished.catch(()=>{}).then(()=>{f.style.overflow='';then?.()})};
 // Drops a little past where it belongs, then bounces back
 const open=()=>{due(-1);if(!f.hidden)return;f.hidden=false;if(calm)return;const h=f.offsetHeight;f.style.overflow='hidden';
  f.animate([{height:'0px',easing:'cubic-bezier(.2,.7,.3,1)'},{height:h*1.16+'px',offset:.42,easing:'ease-in-out'},{height:h*.95+'px',offset:.64,easing:'ease-in-out'},{height:h*1.03+'px',offset:.82,easing:'ease-in-out'},{height:h+'px'}],{duration:900}).finished.catch(()=>{}).then(()=>f.style.overflow='');},close=()=>slide(f.offsetHeight,0,()=>f.hidden=true);
 // Clicking from one page of the site to another keeps the same 30 seconds going. It waits if someone is typing or looking at another tab.
 const inside=document.referrer.startsWith(location.origin+'/')&&performance.getEntriesByType('navigation')[0]?.type==='navigate';
 function due(at){try{if(at)sessionStorage.join=at;return+sessionStorage.join}catch(e){return at}}
 const at=inside&&due()||due(Date.now()+JOIN_AFTER*1e3),wait=ms=>setTimeout(()=>{if(due()===-1||!f.hidden||get('joined'))return;document.hidden||document.activeElement?.matches('input,textarea')||document.querySelector('dialog[open]')?wait(3e3):open()},ms);
 if(at>0)wait(Math.max(at-Date.now(),2e3));
 window.openJoin=()=>{open();box.focus({preventScroll:true})};
 f.querySelector('.later').onclick=close;addEventListener('keydown',e=>{if(e.key==='Escape'&&!f.hidden)close()});
 f.onsubmit=async e=>{e.preventDefault();const email=box.value.trim(),db='projects/cbbproj-76bec/databases/(default)/documents';let ok=false;say.hidden=true;b.disabled=true;
  if(/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email))try{ok=(await fetch(`https://firestore.googleapis.com/v1/${db}:commit`,{method:'POST',body:JSON.stringify({writes:[{update:{name:`${db}/subscribers/${crypto.randomUUID()}`,fields:{email:{stringValue:email}}},updateTransforms:[{fieldPath:'at',setToServerValue:'REQUEST_TIME'}],currentDocument:{exists:false}}]})})).ok}catch(e){}
  b.disabled=false;say.hidden=false;ok?say.replaceChildren(make('b',{},'You’re in.'),make('span',{},' The next one lands around 10 AM Eastern. Check Promotions if you don’t see it.')):say.textContent='That didn’t go through. Check your email address and try again.';
  if(!ok)return;set('joined',1);joined();const start=b.getBoundingClientRect(),h=f.offsetHeight;f.classList.add('done');document.activeElement?.blur();
  if(calm||typeof hippoArt==='undefined')return setTimeout(close,3500);
  celebrate(f,start,h);const t=setTimeout(close,4600);setTimeout(()=>f.onclick=()=>{clearTimeout(t);f.onclick=null;close()},600)}})();
// Someone signed up: the panel fills the screen, the ball goes from the button into the hippo's mouth, and it bursts.
function celebrate(f,start,h){const art=make('div',{className:'catch',innerHTML:hippoArt});art.setAttribute('aria-hidden','true');f.querySelector('.in').prepend(art);f.classList.add('big');
 const svg=art.firstChild,go=(s,frames,o)=>[...art.querySelectorAll(s)].map(e=>e.animate(frames,{fill:'both',...o})),say=f.querySelector('p');
 f.style.overflow='hidden';f.animate([{height:h+'px'},{height:innerHeight+'px'}],{duration:420,easing:'cubic-bezier(.3,.9,.25,1)'});
 const r=svg.getBoundingClientRect(),k=r.width/92,mx=r.left+46*k,my=r.top+74*k,dx=(start.left+start.width/2-mx)/k,dy=(start.top+start.height/2-my)/k,up=Math.min(dy,0)-60,flight={duration:820,delay:260},hit=1080;
 svg.animate([{transform:'translateY(70vh)'},{transform:'none'}],{duration:460,easing:'cubic-bezier(.2,.9,.25,1)',fill:'backwards'});
 go('.in-head',[{transform:'none'},{transform:'translateY(-21px) rotate(-3deg)',offset:.5},{transform:'translateY(-21px) rotate(-3deg)',offset:.8},{transform:'translateY(2px)',offset:.94},{transform:'none'}],{duration:1000,delay:250,easing:'ease-out'});
 go('.in-x',[{transform:`translateX(${dx}px)`},{transform:'none'}],flight);go('.in-y',[{transform:`translateY(${dy}px)`,easing:'cubic-bezier(.2,.6,.4,1)'},{transform:`translateY(${up}px)`,offset:.55,easing:'cubic-bezier(.6,0,.8,.4)'},{transform:'none'}],flight);
 go('.in-spin',[{transform:'scale(1.5) rotate(-540deg)'},{transform:'none'}],flight);go('.in-x',[{visibility:'visible'},{visibility:'hidden'}],{duration:1,delay:hit});go('.in-ball',[{visibility:'hidden'},{visibility:'visible'}],{duration:1,delay:hit});
 svg.animate([{scale:'1 1'},{scale:'1.16 .82'},{scale:'.95 1.08'},{scale:'1 1'}],{duration:420,delay:hit+50});
 say.firstChild.animate([{opacity:0,transform:'scale(2.6)'},{opacity:1,transform:'scale(.94)',offset:.6},{opacity:1,transform:'none'}],{duration:380,delay:hit+90,easing:'cubic-bezier(.3,.8,.4,1)',fill:'both'});
 say.lastChild.animate([{opacity:0,transform:'translateY(12px)'},{opacity:1,transform:'none'}],{duration:350,delay:hit+520,easing:'ease-out',fill:'both'});
 setTimeout(()=>burst(f,mx,my-20*k),hit+60)}
// Basketballs and bits of paper fly out of (x, y), fall, and bounce once or twice off the bottom of the screen
function burst(f,x,y){const c=make('canvas',{className:'burst'}),g=c.getContext('2d'),W=innerWidth,H=innerHeight,d=Math.min(devicePixelRatio||1,2),small=W<600,r=(a,b)=>a+Math.random()*(b-a);c.width=W*d;c.height=H*d;c.setAttribute('aria-hidden','true');f.append(c);g.scale(d,d);
 const reach=Math.min(1,Math.max(.62,W/1100)),bits=[...Array(small?90:150)].map((_,i)=>{const ball=i%6===0,a=r(-Math.PI,0),v=r(500,1500)*reach;return{ball,x,y,vx:Math.cos(a)*v,vy:Math.sin(a)*v*1.05-250,s:ball?r(12,small?20:28):r(5,10),a:r(0,6),w:r(-7,7),c:['#fff','#6d5bd0','#231a4d'][i%3]}});let was=performance.now();const t0=was;
 requestAnimationFrame(function go(now){if(!c.isConnected||f.hidden||now-t0>3600)return c.remove();const t=Math.min(.033,(now-was)/1e3);was=now;g.clearRect(0,0,W,H);
  for(const b of bits){b.vy+=1900*t;if(!b.ball){b.vx*=1-1.6*t;b.vy=Math.min(b.vy,520)}b.x+=b.vx*t;b.y+=b.vy*t;b.a+=b.w*t;if(b.ball&&b.y>H-b.s&&b.vy>0){b.y=H-b.s;b.vy*=-.62}
   g.save();g.translate(b.x,b.y);g.rotate(b.a);if(b.ball){const s=b.s;g.lineWidth=s*.13;g.strokeStyle='#231a4d';g.fillStyle='#ff6b2c';g.beginPath();g.arc(0,0,s,0,7);g.fill();g.stroke();g.beginPath();g.moveTo(-s,0);g.lineTo(s,0);g.moveTo(0,-s);g.lineTo(0,s);g.moveTo(-s*.7,-s*.71);g.quadraticCurveTo(-s*.1,0,-s*.7,s*.71);g.moveTo(s*.7,-s*.71);g.quadraticCurveTo(s*.1,0,s*.7,s*.71);g.stroke()}
   else{g.fillStyle=b.c;g.scale(1,Math.abs(Math.cos(b.a*2))+.15);g.fillRect(-b.s,-b.s*.6,b.s*2,b.s*1.2)}g.restore()}
  requestAnimationFrame(go)})}
// hoopothesiscbb.com/?show=signup plays the thank-you without signing anyone up
if(new URL(location.href).searchParams.get('show')==='signup')(window.hippo||Promise.resolve()).then(()=>setTimeout(()=>{const f=document.getElementById('join'),say=f.querySelector('p'),x=innerWidth>899?innerWidth*.8:innerWidth/2;
 say.hidden=false;say.replaceChildren(make('b',{},'You’re in.'),make('span',{},' The next one lands around 10 AM Eastern. Check Promotions if you don’t see it.'));f.hidden=false;f.classList.add('done');celebrate(f,{left:x,top:170,width:0,height:0},0);
 setTimeout(()=>{f.hidden=true;f.classList.remove('done','big');f.style.overflow='';f.querySelector('.catch')?.remove();say.hidden=true;say.replaceChildren()},4600)},400));
