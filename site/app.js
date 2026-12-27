// The pages: today's trend, the data behind it, past trends, about. Each trend is one JSON file in data/trends.
{
const COMMENTS='cbbproj-76bec';   // Firebase project id. Empty = no comment box.
const $=i=>document.getElementById(i),el=(t,p={},...k)=>{const e=document.createElement(t);Object.assign(e,p);e.append(...k.flat().filter(x=>x!=null));return e};
const js=u=>fetch('data/trends/'+u,{cache:'no-cache'}).then(r=>{if(!r.ok)throw 0;return r.json()}),date=(d,o)=>new Date(d+'T12:00').toLocaleDateString('en-US',o);
const long=d=>date(d,{weekday:'long',month:'long',day:'numeric',year:'numeric'}),short=d=>date(d,{month:'long',day:'numeric',year:'numeric'});let job=0;
const nb=s=>s.split(/(\S*\w-\w\S*)/).map((x,i)=>i%2&&x.length<18?el('span',{className:'nb'},x):x); // keep "5-point" on one line
const linked=s=>s.split(/(https?:\/\/\S+)/).flatMap((x,i)=>i%2?[el('a',{href:x},'see it here')]:nb(x));
const show=(top,main=[])=>{$('top').replaceChildren(...top.filter(x=>x!=null));$('main').replaceChildren(...main.filter(x=>x!=null))};

// ---- the data page
function mathOf(t){if(!(t.math||[]).length)return null;
 const line=([label,left,ans])=>el('p',{className:'eq'},label?el('span',{className:'lab'},label):null,el('span',{},left+' '),el('b',{},'= '+ans));
 return el('section',{className:'math'},el('h2',{},'The math, step by step'),el('p',{className:'note'},'These are the real numbers. Type any line into a calculator and you’ll get the same answer, give or take rounding.'),el('ol',{},t.math.map(s=>el('li',{className:s.end?'end':''},el('p',{},nb(s.say)),...s.eq.map(line)))))}
function csv(t){const q=v=>v==null?'':/[",\n]/.test(v)?`"${String(v).replace(/"/g,'""')}"`:v;return'\ufeff'+[t.cols,...t.rows].map(r=>r.map(q).join(',')).join('\n')}
function save(name,text){const a=el('a',{href:URL.createObjectURL(new Blob([text],{type:'text/csv'})),download:name.replace(/[^\w]+/g,'-').toLowerCase()+'.csv'});a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5e3)}
function tableOf(t){const text=t.cols.map((c,i)=>t.rows.every(r=>r[i]==null||typeof r[i]==='string'&&!/^[\d.%+−-]+$/.test(r[i]))),dec=t.cols.map((c,i)=>t.rows.some(r=>typeof r[i]==='number'&&r[i]%1));
 const cell=(v,i)=>v==null?'':/^https?:/.test(v)?el('a',{href:v},'ESPN'):dec[i]&&typeof v==='number'?v.toFixed(1):typeof v==='number'&&v>=1e3?v.toLocaleString('en-US'):String(v);
 return el('section',{className:'data'},el('div',{className:'head'},el('h2',{},t.title),el('button',{onclick:()=>save(t.title,csv(t))},'Download')),t.note?el('p',{className:'note'},nb(t.note)):null,
  el('div',{className:'scroll',tabIndex:0},el('table',{},el('thead',{},el('tr',{},t.cols.map((c,i)=>el('th',{className:text[i]?'t':''},c)))),el('tbody',{},t.rows.map((r,k)=>el('tr',{className:t.hi.includes(k)?'me':''},r.map((v,i)=>el('td',{className:text[i]?'t':''},cell(v,i)))))))))}

// ---- sharing
function shareButton(t){const url=new URL(`t/${t.date}/`,document.baseURI).href,b=el('button',{className:'share'},navigator.share?'Share':'Copy link');
 b.onclick=async()=>{if(navigator.share){try{await navigator.share({title:t.title,url})}catch{}return}
  try{await navigator.clipboard.writeText(url);b.textContent='Link copied'}catch{prompt('Copy this link:',url)}setTimeout(()=>b.textContent='Copy link',2500)};return b}

// ---- comments: kept in a small free Firebase database. comments.rules says what's allowed in.
function comments(day){if(!COMMENTS)return null;const db=`projects/${COMMENTS}/databases/(default)/documents`,post=(what,body)=>fetch(`https://firestore.googleapis.com/v1/${db}:${what}`,{method:'POST',body:JSON.stringify(body)}).then(r=>{if(!r.ok)throw 0;return r.json()});
 const list=el('ul',{className:'said'}),empty=el('p',{className:'note'},'Loading comments…'),say=el('p',{className:'note',role:'status'}),send=el('button',{type:'submit'},'Post');
 const add=(name,text,at,first)=>{const li=el('li',{},el('b',{},name),el('time',{},at.toLocaleDateString('en-US',{month:'short',day:'numeric'})),el('p',{},text));first?list.prepend(li):list.append(li);empty.hidden=true};
 const name=el('input',{id:'c-name',maxLength:40,required:true,autocomplete:'nickname'}),email=el('input',{id:'c-email',type:'email',maxLength:200,required:true,autocomplete:'email'}),text=el('textarea',{id:'c-text',maxLength:1000,required:true}),trap=el('input',{className:'hp',tabIndex:-1,autocomplete:'off',ariaHidden:'true'});try{name.value=localStorage.name||'';email.value=localStorage.email||''}catch{}
 const form=el('form',{onsubmit:async e=>{e.preventDefault();const n=name.value.trim(),t=text.value.trim(),m=email.value.trim();if(!n||!t||!m||trap.value)return;if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(m)){say.textContent='That email doesn’t look right.';return}
  if(/https?:\/\/|www\./i.test(n+' '+t)){say.textContent='Links aren’t allowed. Take it out and try again.';return}
  send.disabled=true;say.textContent='';try{const f=v=>({stringValue:v});const id=crypto.randomUUID(),doc=(where,fields)=>({update:{name:`${db}/${where}/${id}`,fields},updateTransforms:[{fieldPath:'at',setToServerValue:'REQUEST_TIME'}],currentDocument:{exists:false}}),c=doc('comments',{day:f(day),name:f(n),text:f(t)});
   // the email goes in its own private folder. If the database rules are still the old ones, post without it.
   await post('commit',{writes:[c,doc('emails',{email:f(m)})]}).catch(()=>post('commit',{writes:[c]}));add(n,t,new Date(),true);text.value='';say.textContent='Posted.';try{localStorage.name=n;localStorage.email=m}catch{}}catch{say.textContent='That didn’t post. Try again in a minute.'}send.disabled=false}},
  el('label',{htmlFor:'c-name'},'Name',name),el('label',{htmlFor:'c-email'},'Email (only Will sees this)',email),el('label',{htmlFor:'c-text'},'Comment',text),trap,send,say);
 post('runQuery',{structuredQuery:{from:[{collectionId:'comments'}],where:{fieldFilter:{field:{fieldPath:'day'},op:'EQUAL',value:{stringValue:day}}},limit:300}}).then(r=>{const c=r.filter(x=>x.document).map(x=>x.document.fields).sort((a,b)=>a.at.timestampValue<b.at.timestampValue?1:-1);c.forEach(f=>add(f.name.stringValue,f.text.stringValue,new Date(f.at.timestampValue)));if(!c.length)empty.textContent='Nobody’s said anything yet. Go first.'}).catch(()=>empty.textContent='Comments didn’t load.');
 return el('div',{className:'two',id:'comments'},el('section',{},el('h2',{},'What do you think?'),form),el('section',{},el('h2',{},'Comments'),empty,list))}

// ---- pages
const wall=days=>el('div',{className:'wall'},days.map(d=>el('a',{href:`t/${d.date}/`},d.img?el('img',{src:`data/trends/${d.date}.png`,alt:'',loading:'lazy',width:1200,height:630}):el('div',{className:'blank'},d.title),el('b',{},nb(d.title)),el('span',{},long(d.date)))));
async function route(){const me=++job,h=location.hash,m=h.match(/^#(data|card)?-?(\d{4}-\d\d-\d\d)?$/)||[],kind=/^#(about|credits)$/.test(h)?'about':h==='#past'?'past':m[1]||'today';
 for(const[i,k]of[['t','today'],['d','data'],['p','past'],['a','about']]){const a=$('nav-'+i),on=k===kind;a.className=on?'on':'';on?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current')}
 document.body.dataset.page=kind;if(h!=='#credits')scrollTo(0,0);
 if(kind==='about'){document.title='About · Hoopothesis';show([$('about-top').content.cloneNode(true)],[$('about').content.cloneNode(true)]);if(h==='#credits')$('credits').scrollIntoView();return}
 try{const all=await js('index.json');if(me!==job)return;
  if(kind==='past'){document.title='Past trends · Hoopothesis';return show([el('h1',{},'Every trend so far')],[wall([...all].reverse())])}
  const want=m[2]||(kind==='today'&&document.documentElement.dataset.day),f=all.findIndex(x=>x.date===want),i=f<0?all.length-1:f,last=i===all.length-1,t=await js(all[i].date+'.json');if(me!==job)return;
  $('nav-t').textContent='Today';$('nav-d').href='#data'+(last?'':'-'+t.date);document.title=t.title+' · Hoopothesis';
  const head=[el('p',{className:'day'},long(t.date)),el('h1',{},nb(t.title)),el('p',{className:'say'},nb(t.text))];
  if(kind==='data')return show(head,[el('section',{},el('h2',{},'How we got it'),el('ol',{},t.how.map(x=>el('li',{},linked(x))))),mathOf(t),...t.tables.map(tableOf),t.file?el('section',{className:'data'},el('h2',{},'Every row we used'),el('p',{className:'note'},t.file.about),el('a',{className:'go',href:'data/trends/'+t.file.name,download:t.file.name},'Download the full data')):null,el('p',{className:'note',style:'margin-top:36px'},'Includes games through '+short(t.through)+'.')]);
  if(kind==='card'){document.body.className='card';const n=t.title.length;show([el('div',{className:'hero'},el('div',{},el('h1',{style:`font-size:${n>62?44:n>42?52:62}px`},nb(t.title))),el('div',{className:'panel'},chart(t.chart,t.title)))]);if((t.chart.rows||[]).length>8){const q=document.querySelector('.panel').style;q.zoom=1;q.height='490px'}return fit()}
  show([el('div',{className:'hero'},el('div',{className:'words'},head,el('p',{className:'row'},el('a',{className:'go main',href:'#data'+(last?'':'-'+t.date)},'See the data'),shareButton(t),all[i].img?el('a',{className:'go',href:`data/trends/${t.date}.png`,download:`hoopothesis-${t.date}.png`},'Save image'):null),el('img',{className:'sit',src:'mark.svg',alt:'',width:158,height:168})),
   el('div',{className:'panel'},chart(t.chart,t.title),t.note?el('p',{className:'note'},nb(t.note)):null))],[comments(t.date),all.length>1?el('section',{className:'data'},el('div',{className:'head'},el('h2',{},'More trends'),el('a',{href:'#past'},'See them all')),wall(all.filter(d=>d.date!==t.date).slice(-3).reverse())):null]);
 }catch(e){if(me===job)show([el('p',{},'Today’s trend didn’t load. Try again in a minute.')])}}
// Shrink tall charts so they fit the share picture
function fit(){requestAnimationFrame(()=>{const s=document.querySelector('.plot svg');if(!s)return fit();const room=(document.querySelector('.panel').style.zoom?450:360)-(document.querySelector('.key')?.offsetHeight||0);if(+s.getAttribute('height')>room){s.style.height=room+'px';s.style.width='100%'}document.body.dataset.ready=1})}
addEventListener('hashchange',route);route();
}
