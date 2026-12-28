// The opening: a shot goes up, the hippo catches it, then it shrinks into the logo in the corner.
// Plays every time the site is opened or reloaded, but not when someone clicks from one page of it to another, and never
// for people who ask for less motion. Tap or press a key to skip. `hippo` tells the newsletter sign-up when it's over.
// The same drawing as mark.svg, in two layers: the head moves, the jaw stays put, and the ball is free to drop. The newsletter
// sign-up uses it too (celebrate, in app.js).
const hippoArt=`<svg viewBox="4 2 92 98"><g class="in-jaw"><path d="M14 44h72v44H14z" fill="#231a4d"/></g>
 <g class="in-ball"><g transform="translate(50 76) rotate(20)"><circle r="15" fill="#ff6b2c"/><path fill="none" stroke="#231a4d" stroke-width="1.65" d="M-15 0H15M0 -15V15M-10.5 -10.65Q-1.5 0 -10.5 10.65M10.5 -10.65Q1.5 0 10.5 10.65"/></g></g>
 <g class="in-jaw"><path d="M21 90V72q5-5 10 0V90zM69 90V72q5-5 10 0V90z" fill="#fff"/><path d="M9 82Q13 88 50 88T91 82Q93 103 50 103T9 82z" fill="#6d5bd0"/></g>
 <g class="in-head"><g fill="#6d5bd0"><circle cx="25" cy="14" r="9"/><circle cx="75" cy="14" r="9"/><path d="M22 34Q22 8 50 8T78 34L84 60H16z"/></g><circle cx="25" cy="14" r="4" fill="#231a4d"/><circle cx="75" cy="14" r="4" fill="#231a4d"/>
 <path d="M7 52Q7 37 28 38Q50 41 72 38Q93 37 93 52Q93 67 74 65Q50 60 26 65Q7 67 7 52z" fill="#6d5bd0"/><path d="M7 52Q7 67 26 65Q50 60 74 65Q93 67 93 52" fill="none" stroke="#231a4d" stroke-width="2"/><ellipse cx="27" cy="49" rx="5" ry="3.5" fill="#231a4d" transform="rotate(-20 27 49)"/><ellipse cx="73" cy="49" rx="5" ry="3.5" fill="#231a4d" transform="rotate(20 73 49)"/>
 <circle cx="37" cy="26" r="7" fill="#fff"/><circle cx="63" cy="26" r="7" fill="#fff"/><g class="in-eyes"><circle cx="38.5" cy="28" r="3.5" fill="#231a4d"/><circle cx="61.5" cy="28" r="3.5" fill="#231a4d"/></g><path d="M28 21l15-3M72 21l-15-3" stroke="#231a4d" stroke-width="3" stroke-linecap="round"/></g>
 <g class="in-x"><g class="in-y"><g class="in-spin"><g transform="translate(50 76) rotate(20)"><circle r="15" fill="#ff6b2c"/><path fill="none" stroke="#231a4d" stroke-width="1.65" d="M-15 0H15M0 -15V15M-10.5 -10.65Q-1.5 0 -10.5 10.65M10.5 -10.65Q1.5 0 10.5 10.65"/></g></g></g></g></svg>`;
(()=>{const inside=document.referrer.startsWith(location.origin+'/')&&performance.getEntriesByType('navigation')[0]?.type==='navigate';
 if(inside||/^#(card|graph|both|mail)/.test(location.hash)||document.hidden||matchMedia('(prefers-reduced-motion:reduce)').matches||!Element.prototype.animate)return;
 let done,open;window.hippo=new Promise(ok=>done=ok);window.curtain=new Promise(ok=>open=ok);  // the graph starts building as the screen clears
 const box=document.createElement('div');box.className='intro';box.setAttribute('aria-hidden','true');
 box.innerHTML=hippoArt;
 document.documentElement.classList.add('opening');document.body.append(box);
 // A real shot: the ball flies in from the right in front of everything, then sits behind the lip and teeth once it lands
 const svg=box.firstChild,go=(s,frames,o)=>[...box.querySelectorAll(s)].map(e=>e.animate(frames,{fill:'both',...o})),from=innerWidth/2/(svg.clientWidth/92)+30,flight={duration:760,delay:420};let over=false;
 const finish=()=>{if(over)return;over=true;svg.getAnimations().forEach(x=>x.cancel());const mark=document.querySelector('.brand img'),a=svg.getBoundingClientRect(),b=mark.getBoundingClientRect(),o={duration:620,easing:'cubic-bezier(.7,0,.2,1)',fill:'both'};
  // Fly to where the logo sits, while the screen fades off the page behind it
  const fly=svg.animate([{transform:'none'},{transform:`translate(${b.left+b.width/2-a.left-a.width/2}px,${b.top+b.height/2-a.top-a.height/2}px) scale(${b.height/a.height})`}],o);
  setTimeout(open,260);box.animate([{backgroundColor:'#fff'},{backgroundColor:'rgba(255,255,255,0)'}],{...o,duration:480,delay:80});document.documentElement.classList.remove('opening');document.documentElement.classList.add('opened');
  const end=()=>{done();open();box.remove();document.documentElement.classList.remove('opened')};fly.finished.then(end,end);setTimeout(end,1200)};
 svg.animate([{transform:'translateY(60vh)'},{transform:'none'}],{duration:480,easing:'cubic-bezier(.2,.9,.25,1)',fill:'backwards'});
 go('.in-eyes',[{transform:'none'},{transform:'translate(3px,-3.5px)',offset:.25},{transform:'translate(1px,-4px)',offset:.6},{transform:'none'}],{duration:860,delay:340});  // watches the ball
 go('.in-head',[{transform:'none'},{transform:'translateY(-19px) rotate(-3deg)',offset:.5},{transform:'translateY(-19px) rotate(-3deg)',offset:.8},{transform:'translateY(1.5px)',offset:.94},{transform:'none'}],{duration:1000,delay:380,easing:'ease-out'}); // opens wide, then chomps
 go('.in-x',[{transform:`translateX(${from}px)`},{transform:'none'}],flight);
 go('.in-y',[{transform:'translateY(10px)',easing:'cubic-bezier(.2,.6,.4,1)'},{transform:'translateY(-66px)',offset:.5,easing:'cubic-bezier(.6,0,.8,.4)'},{transform:'none'}],flight);
 go('.in-spin',[{transform:'scale(1.35) rotate(400deg)'},{transform:'none'}],flight);
 go('.in-x',[{visibility:'visible'},{visibility:'hidden'}],{duration:1,delay:1180});go('.in-ball',[{visibility:'hidden'},{visibility:'visible'}],{duration:1,delay:1180});
 const thump=svg.animate([{scale:'1 1'},{scale:'1.07 .92'},{scale:'.98 1.03'},{scale:'1 1'}],{duration:320,delay:1260});
 thump.finished.then(()=>setTimeout(finish,220),()=>{});for(const e of['pointerdown','keydown','wheel'])addEventListener(e,finish,{once:true,passive:true});setTimeout(finish,2800)})();
