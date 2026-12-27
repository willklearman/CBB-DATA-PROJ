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
 const line=([label,left,ans])=>el('p',{className:'eq'},label?el('span',{className:'lab'},label):null,el('span',{},left+' ='),el('b',{},ans));
 return el('section',{className:'side math'},el('div',{},el('h2',{},'The math, step by step'),el('p',{className:'note'},'These are the real numbers. Type any line into a calculator and you’ll get the same answer, give or take rounding.')),el('ol',{},t.math.map(s=>el('li',{className:s.end?'end':''},el('p',{},nb(s.say)),el('div',{className:'eqs'},s.eq.map(line))))))}
function csv(t){const q=v=>v==null?'':/[",\n]/.test(v)?`"${String(v).replace(/"/g,'""')}"`:v;return'\ufeff'+[t.cols,...t.rows].map(r=>r.map(q).join(',')).join('\n')}
function save(name,text){const a=el('a',{href:URL.createObjectURL(new Blob([text],{type:'text/csv'})),download:name.replace(/[^\w]+/g,'-').toLowerCase()+'.csv'});a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5e3)}
// Tables: a bar inside the column that matters, tap a heading to sort, first 10 rows until you ask for more.
// Tables with the same columns share one spot, with tabs to switch.
const KEY=['Midrange %','Threes tried','Made the change','Chance to win an even game','Home team won','Champion’s minutes from transfers'],DULL=/^(Rank|Games|Teams|Players|Player pairs|Season|Date|Box score|Minutes)$/;
const num=v=>typeof v==='number'?v:typeof v==='string'&&/^[+−-]?[\d,.]+%?$/.test(v)?parseFloat(v.replace('−','-').replace(/,/g,'')):null;
function tableOf(set){let t=set[0],sort=null,open=false;const box=el('section',{className:'data'});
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
   el('div',{className:'head'},el('h2',{},t.title),el('button',{className:'quiet',onclick:()=>save(t.title,csv(t))},'Download')),t.note?el('p',{className:'note'},nb(t.note)):null,
   el('div',{className:'scroll',tabIndex:0},el('table',{className:cols.length<5?'slim':''},el('thead',{},el('tr',{},cols.map(head))),el('tbody',{},shown.map(k=>el('tr',{className:t.hi.includes(k)?'me':''},rows[k].map((v,i)=>el('td',{className:(nums[i]?'':'t')+(i===key?' big':'')},cell(v,i)))))))),
   rows.length>14?el('button',{className:'more',onclick:()=>{open=!open;paint();if(!open)box.scrollIntoView()}},many?`Show all ${rows.length}`:'Show fewer'):null].filter(Boolean))};
 paint();return box}
const tables=all=>{const sets=[];for(const t of all){const s=sets.at(-1);s&&s[0].cols.join()===t.cols.join()&&s.length<6?s.push(t):sets.push([t])}return sets.map(tableOf)};

// ---- the test behind the trend, run on past seasons
const proofOf=t=>t.proof?el('section',{className:'proof'},el('div',{},el('h2',{},t.proof.title),el('p',{},nb(t.proof.text))),el('div',{className:'panel'},chart(t.proof.chart,t.proof.title))):null;

// ---- build your own chart: any two numbers, all of D1, plus one team's full report card
function builder(t){const box=el('section',{className:'data build'});fetch('data/trends/teams.json',{cache:'no-cache'}).then(r=>r.json()).then(f=>{
 const key=f.cols.map(c=>c[0]),at=k=>4+key.indexOf(k),low=new Set(f.cols.filter(c=>!c[2]).map(c=>c[0])),name=k=>f.cols[key.indexOf(k)][1],ok=(t.explore||[]).every(k=>key.includes(k))&&t.explore?.length===2;
 let [x,y]=ok?t.explore:['off','dfn'],team=(f.teams.find(r=>String(r[0])===String(t.subject))||f.teams[0])[0],conf='',champs=false;
 const opt=(list,v)=>list.map(([k,l])=>el('option',{value:k,selected:String(k)===String(v)},l)),pick=(label,list,v,set)=>{const s=el('select',{onchange:()=>{set(s.value);paint()}},opt(list,v));return el('label',{},label,s)};
 const stats=f.cols.map(c=>[c[0],c[1]]),plot=el('div',{className:'panel'}),says=el('p',{className:'saying'}),sheet=el('div',{className:'sheet'}),confs=[...new Set(f.teams.map(r=>r[2]).filter(Boolean))].sort();
 const ax=(k,v)=>{const lo=Math.min(...v),hi=Math.max(...v),d=(hi-lo)*.06||1;return{label:name(k)+(low.has(k)?' (lower is better)':''),lo:lo-d,hi:hi+d}};
 const paint=()=>{const i=at(x),j=at(y),all=f.teams.filter(r=>r[i]!=null&&r[j]!=null),old=champs?f.champs.filter(r=>r[i]!=null&&r[j]!=null):[],every=[...all,...old];
  const face=new Set(conf?all.filter(r=>r[2]===conf).map(r=>r[0]):all.slice(0,30).map(r=>r[0])),tip=r=>`${r[1]}: ${name(x)} ${r[i]}, ${name(y)} ${r[j]}`;
  const points=[...old.map(r=>[r[i],r[j],tip(r)+' (champion)',2,0,r[1]]),...all.map(r=>{const me=r[0]===team,p=[r[i],r[j],tip(r),me?1:0,me?1:0,r[1]];return me||face.has(r[0])?[...p,r[0]]:p})];
  plot.replaceChildren(chart({type:'dots',x:ax(x,every.map(r=>r[i])),y:ax(y,every.map(r=>r[j])),points,legend:old.length?['This season',f.teams.find(r=>r[0]===team)[1],'Past champions, same date']:null},name(y)+' against '+name(x)));
  const mean=k=>all.reduce((a,r)=>a+r[k],0)/all.length,mx=mean(i),my=mean(j),cov=(a,b,p,q)=>all.reduce((n,r)=>n+(r[a]-p)*(r[b]-q),0),c=cov(i,j,mx,my)/Math.sqrt(cov(i,i,mx,mx)*cov(j,j,my,my)),m=Math.abs(c),lx=name(x),ly=name(y);
  says.textContent=x===y?'Pick two different numbers to compare them.':m<.15?`These two have almost nothing to do with each other (${c.toFixed(2)}, where 0 is no link and 1 is a perfect one).`:`${m>.65?'Strong':m>.35?'Real, but loose':'Weak'} link: teams higher in “${lx}” are usually ${c>0?'higher':'lower'} in “${ly}” (${c.toFixed(2)}, where 0 is no link and ${c>0?'1':'−1'} is a perfect one).`;
  const me=f.teams.find(r=>r[0]===team);sheet.replaceChildren(el('h3',{},el('img',{src:`logos/${team}.png`,alt:'',onerror(){this.remove()}}),`${me[1]}, ${me[3]}`),el('p',{className:'note'},`Where it ranks in every number we track. A full bar is best in D1 for ratings, shooting and winning. For style, like pace, a full bar just means the most.`),
   el('ul',{},f.cols.map(([k,l,more])=>{const v=me[at(k)];if(v==null)return null;const o=f.teams.map(r=>r[at(k)]).filter(q=>q!=null),rank=o.filter(q=>more?q>v:q<v).length+1,bar=el('b');bar.style.width=Math.max(100*(1-(rank-1)/(o.length-1)),2)+'%';return el('li',{className:rank<=25?'top':''},el('span',{},l),el('i',{},bar),el('strong',{},String(v).replace('-','−')),el('em',{},'#'+rank))})))};
 const past=el('input',{type:'checkbox',onchange(){champs=this.checked;paint()}});
 box.append(el('h2',{},'Build your own chart'),el('p',{className:'note'},`Pick any two numbers and see all of D1 at once. Updated ${date(f.through,{month:'long',day:'numeric'})}, for ${f.season}.`),
  el('div',{className:'pick'},pick('Left to right',stats,x,v=>x=v),pick('Bottom to top',stats,y,v=>y=v),pick('Highlight',[...f.teams].sort((a,b)=>a[1].localeCompare(b[1])).map(r=>[r[0],r[1]]),team,v=>team=+v),pick('Logos for',[['','The 30 best teams'],...confs.map(c=>[c,c])],conf,v=>conf=v)),
  plot,says,f.champs.length?el('label',{className:'check'},past,'Add every past champion, on this same date'):'',sheet);paint()}).catch(()=>box.remove());return box}

// ---- sharing
function shareButton(t){const url=new URL(`t/${t.date}/`,document.baseURI).href,b=el('button',{className:'share'},navigator.share?'Share':'Copy link');
 b.onclick=async()=>{if(navigator.share){try{await navigator.share({title:t.title,url})}catch{}return}
  try{await navigator.clipboard.writeText(url);b.textContent='Link copied'}catch{prompt('Copy this link:',url)}setTimeout(()=>b.textContent='Copy link',2500)};return b}

// ---- comments: kept in a small free Firebase database. comments.rules says what's allowed in.
function comments({date:day,title}){if(!COMMENTS)return null;const db=`projects/${COMMENTS}/databases/(default)/documents`,post=(what,body)=>fetch(`https://firestore.googleapis.com/v1/${db}:${what}`,{method:'POST',body:JSON.stringify(body)}).then(r=>{if(!r.ok)throw 0;return r.json()});
 const list=el('ul',{className:'said'}),empty=el('p',{className:'note'},'Loading comments…'),say=el('p',{className:'note',role:'status'}),send=el('button',{type:'submit'},'Post');
 const add=(name,text,at,first)=>{const li=el('li',{},el('b',{},name),el('time',{},at.toLocaleDateString('en-US',{month:'short',day:'numeric'})),el('p',{},text));first?list.prepend(li):list.append(li);empty.hidden=true};
 const name=el('input',{id:'c-name',maxLength:40,required:true,autocomplete:'nickname'}),email=el('input',{id:'c-email',type:'email',maxLength:200,required:true,autocomplete:'email'}),text=el('textarea',{id:'c-text',maxLength:1000,required:true}),trap=el('input',{className:'hp',tabIndex:-1,autocomplete:'off',ariaHidden:'true'});try{name.value=localStorage.name||'';email.value=localStorage.email||''}catch{}
 const form=el('form',{onsubmit:async e=>{e.preventDefault();const n=name.value.trim(),t=text.value.trim(),m=email.value.trim();if(!n||!t||!m||trap.value)return;if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(m)){say.textContent='That email doesn’t look right.';return}
  if(/https?:\/\/|www\./i.test(n+' '+t)){say.textContent='Links aren’t allowed. Take it out and try again.';return}
  send.disabled=true;say.textContent='';try{const f=v=>({stringValue:v});const id=crypto.randomUUID(),doc=(where,fields)=>({update:{name:`${db}/${where}/${id}`,fields},updateTransforms:[{fieldPath:'at',setToServerValue:'REQUEST_TIME'}],currentDocument:{exists:false}}),c=doc('comments',{day:f(day),name:f(n),text:f(t)});
   // the email goes in its own private folder. If the database rules are still the old ones, post without it.
   await post('commit',{writes:[c,doc('emails',{email:f(m)})]}).catch(()=>post('commit',{writes:[c]}));add(n,t,new Date(),true);text.value='';say.textContent='Posted.';try{localStorage.name=n;localStorage.email=m}catch{}}catch{say.textContent='That didn’t post. Try again in a minute.'}send.disabled=false}},
  el('div',{className:'pair'},el('label',{htmlFor:'c-name'},'Name',name),el('label',{htmlFor:'c-email'},'Email (only Will sees this)',email)),el('label',{htmlFor:'c-text'},'Your take on this trend',text),trap,send,say);
 post('runQuery',{structuredQuery:{from:[{collectionId:'comments'}],where:{fieldFilter:{field:{fieldPath:'day'},op:'EQUAL',value:{stringValue:day}}},limit:300}}).then(r=>{const c=r.filter(x=>x.document).map(x=>x.document.fields).sort((a,b)=>a.at.timestampValue<b.at.timestampValue?1:-1);c.forEach(f=>add(f.name.stringValue,f.text.stringValue,new Date(f.at.timestampValue)));if(!c.length)empty.textContent='Nobody’s said anything about this one yet. Go first.'}).catch(()=>empty.textContent='Comments didn’t load.');
 return el('section',{id:'comments'},el('div',{className:'about-this'},el('h2',{},'Comments on this trend'),el('p',{},el('span',{},short(day)),nb(title))),el('div',{className:'two'},el('div',{},empty,list),form))}

// ---- pages
const mini=d=>{const box=el('div',{className:'mini'});new IntersectionObserver((e,o)=>{if(!e.some(x=>x.isIntersecting))return;o.disconnect();js(d.date+'.json').then(t=>box.append(chart(t.chart,t.title,true))).catch(()=>{})},{rootMargin:'300px'}).observe(box);return box};
const wall=days=>el('div',{className:'wall'},days.map(d=>el('a',{href:`t/${d.date}/`},mini(d),el('b',{},nb(d.title)),el('span',{},long(d.date)))));
async function route(){const me=++job,h=location.hash,m=h.match(/^#(data|card)?-?(\d{4}-\d\d-\d\d)?$/)||[],kind=/^#(about|credits)$/.test(h)?'about':h==='#past'?'past':m[1]||'today';
 for(const[i,k]of[['t','today'],['d','data'],['p','past'],['a','about']]){const a=$('nav-'+i),on=k===kind;a.className=on?'on':'';on?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current')}
 document.body.dataset.page=kind;if(h!=='#credits')scrollTo(0,0);
 if(kind==='about'){document.title='About · Hoopothesis';show([$('about-top').content.cloneNode(true)],[$('about').content.cloneNode(true)]);if(h==='#credits')$('credits').scrollIntoView();return}
 try{const all=await js('index.json');if(me!==job)return;
  if(kind==='past'){document.title='Past trends · Hoopothesis';return show([el('h1',{},'Every trend so far')],[wall([...all].reverse())])}
  const want=m[2]||(kind==='today'&&document.documentElement.dataset.day),f=all.findIndex(x=>x.date===want),i=f<0?all.length-1:f,last=i===all.length-1,t=await js(all[i].date+'.json');if(me!==job)return;
  $('nav-t').textContent='Today';$('nav-d').href='#data'+(last?'':'-'+t.date);document.title=t.title+' · Hoopothesis';
  const head=[el('p',{className:'day'},long(t.date)),el('h1',{},nb(t.title)),el('p',{className:'say'},nb(t.text))];
  if(kind==='data')return show([...head,el('p',{className:'row'},el('a',{className:'go',href:last?'#':`t/${t.date}/`},'See the chart'))],[el('section',{className:'side'},el('h2',{},'How we got it'),el('ol',{},t.how.map(x=>el('li',{},linked(x))))),proofOf(t),...tables(t.tables),builder(t),mathOf(t),t.file?el('section',{className:'data'},el('h2',{},'Every row we used'),el('p',{className:'note'},t.file.about),el('a',{className:'go',href:'data/trends/'+t.file.name,download:t.file.name},'Download the full data')):null,el('p',{className:'note',style:'margin-top:36px'},'Includes games through '+short(t.through)+'.')]);
  if(kind==='card'){document.body.className='card';const n=t.title.length;show([el('div',{className:'hero'},el('div',{},el('h1',{style:`font-size:${n>62?44:n>42?52:62}px`},nb(t.title))),el('div',{className:'panel'},chart(t.chart,t.title)))]);if((t.chart.rows||[]).length>8){const q=document.querySelector('.panel').style;q.zoom=1;q.height='490px'}return fit()}
  const n=t.title.length;show([el('div',{className:'lead'},head[0],el('h1',{className:n>58?'long':n>40?'mid':''},nb(t.title)),head[2]),
   el('div',{className:'panel'+(t.chart.rows?' rows':'')},chart(t.chart,t.title),el('div',{className:'foot'},el('p',{className:'note'},nb(t.note||'')),
    el('p',{className:'row'},el('a',{className:'go main',href:'#data'+(last?'':'-'+t.date)},'See the data'),shareButton(t),all[i].img?el('a',{className:'go',href:`data/trends/${t.date}.png`,download:`hoopothesis-${t.date}.png`},'Save image'):null))),comments(t)],[all.length>1?el('section',{className:'data'},el('div',{className:'head'},el('h2',{},'More trends'),el('a',{href:'#past'},'See them all')),wall(all.filter(d=>d.date!==t.date).slice(-3).reverse())):null]);
 }catch(e){if(me===job)show([el('p',{},'Today’s trend didn’t load. Try again in a minute.')])}}
// Shrink tall charts so they fit the share picture
function fit(){requestAnimationFrame(()=>{const s=document.querySelector('.plot svg');if(!s)return fit();const room=(document.querySelector('.panel').style.zoom?450:360)-(document.querySelector('.key')?.offsetHeight||0);if(+s.getAttribute('height')>room){s.style.height=room+'px';s.style.width='100%'}document.body.dataset.ready=1})}
addEventListener('hashchange',route);route();
}
// The newsletter strip at the top. Set NEWSLETTER to false to hide it.
const NEWSLETTER=true;
(()=>{const f=document.getElementById('join');if(!f)return;const say=f.querySelector('p'),b=f.querySelector('button'),box=f.querySelector('input');let done;try{done=localStorage.joined}catch(e){}
 if(!NEWSLETTER||done||location.hash.startsWith('#card'))return;f.hidden=false;
 f.onsubmit=async e=>{e.preventDefault();const email=box.value.trim(),db='projects/cbbproj-76bec/databases/(default)/documents';let ok=false;say.hidden=true;b.disabled=true;
  if(/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email))try{ok=(await fetch(`https://firestore.googleapis.com/v1/${db}:commit`,{method:'POST',body:JSON.stringify({writes:[{update:{name:`${db}/subscribers/${crypto.randomUUID()}`,fields:{email:{stringValue:email}}},updateTransforms:[{fieldPath:'at',setToServerValue:'REQUEST_TIME'}],currentDocument:{exists:false}}]})})).ok}catch(e){}
  b.disabled=false;say.hidden=false;say.textContent=ok?'You’re in. The next trend will be in your inbox around 7 AM Eastern.':'That didn’t go through. Check your email address and try again.';
  if(ok){f.classList.add('done');try{localStorage.joined=1}catch(e){}}}})();
