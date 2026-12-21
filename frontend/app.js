/* A small Streamlit component: all scoring and answer matching happen in Python. */
let board, lastEffect = null, muted = true, audio, pending = false;
let renderSignature='', draftKey='', serverOffset=0;
try { muted = localStorage.getItem('showdown-muted') !== 'false'; } catch (_) {}
const icons={bolt:'<path d="m13 2-9 12h7l-1 8 10-12h-7l1-8Z"/>',sound:'<path d="m11 5-6 4H2v6h3l6 4V5Z"/><path d="M15 8a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>',mute:'<path d="m11 5-6 4H2v6h3l6 4V5Z"/><path d="m16 9 6 6m0-6-6 6"/>',expand:'<path d="M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5"/>',check:'<path d="m5 12 4 4L19 6"/>',info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-10v1"/>',arrow:'<path d="M4 12h16m-6-6 6 6-6 6"/>',trophy:'<path d="M8 3h8v6a4 4 0 0 1-8 0V3Zm4 10v6m-4 2h8M8 5H4v3a4 4 0 0 0 4 4m8-7h4v3a4 4 0 0 1-4 4"/>'};
const icon=(name)=>`<svg viewBox="0 0 24 24" aria-hidden="true">${icons[name]}</svg>`;
const esc=(v)=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function message(type, extra={}) { window.parent.postMessage({isStreamlitMessage:true,type,...extra},'*'); }
function resize(){ message('streamlit:setFrameHeight',{height:Math.ceil(document.documentElement.getBoundingClientRect().height)}); }
function send(action,payload={}) {
  if(pending)return;
  if(window.parent===window){ preview(action,payload); return; }
  pending=true;
  document.querySelectorAll('[data-action],#guess-form button').forEach(b=>b.disabled=true);
  message('streamlit:setComponentValue',{value:{action,payload:{...payload,timer_id:board.timer?.id},id:crypto.randomUUID()},dataType:'json'});
}
function render(b){
  const wasPending=pending;
  board=b;pending=false;
  serverOffset=b.server_now?b.server_now*1000-Date.now():0;
  const {server_now,...visualBoard}=b;
  const signature=JSON.stringify(visualBoard)+'|'+muted;
  if(signature===renderSignature&&!wasPending){updateClock();return;}
  const nextDraftKey=[b.event,b.round,b.timer?.id].join(':');
  const savedDraft=nextDraftKey===draftKey&&b.timer?.status!=='expired'?(document.getElementById('guess')?.value||''):'';
  const focused=document.activeElement?.id==='guess';
  const selection=document.getElementById('guess')?.selectionStart;
  renderSignature=signature;draftKey=nextDraftKey;
  const host=b.host, qnum=b.round+1;
  document.getElementById('app').innerHTML=`<main class="shell ${host?'':'projector'}">
    <header class="topbar"><div class="brand"><div class="brandmark">${icon('bolt')}</div><span>survey<span>showdown</span></span></div><div class="answer-clock" id="answer-clock"><span class="clock-label">Answer timer</span><strong id="clock-value" role="timer" aria-label="Time remaining">1:00</strong><span id="clock-state">Ready</span></div><div class="toptools"><span class="status"><span class="dot"></span>${b.demo?'Rehearsal board':'Event '+esc(b.event||'')}</span><button class="iconbutton" id="sound" aria-label="${muted?'Enable':'Mute'} sounds" title="${muted?'Enable':'Mute'} sounds">${icon(muted?'mute':'sound')}</button><button class="iconbutton fullscreen" id="fullscreen" aria-label="Open fullscreen" title="Fullscreen">${icon('expand')}</button></div></header>
    <div class="pagehead"><div><h1>Let the guessing begin.</h1><p>Find the crowd favourites. Take the round.</p></div><span class="round-chip">Round ${qnum} of ${b.totalRounds} &nbsp; / &nbsp; ${b.multiplier}× points</span></div>
    <div class="layout"><section class="stage" aria-label="Game board">
    ${scoreboard(b)}
    <div class="board"><div class="boardmeta">Survey says</div><h2 class="question" id="question">${esc(b.question)}</h2><div class="respondents">${b.manual?'Host-prepared answers':b.demo?'Practice answers · replace with your survey':`${b.respondents} people answered`} &nbsp;·&nbsp; Top ${b.answers.length} answers on the board</div>
    <div class="answers">${b.answers.map((a,i)=>`<${host?'button':'div'} class="answer ${a.revealed?'revealed':''}" ${host?`data-action="reveal" data-index="${i}" ${a.revealed||b.awarded?'disabled':''} aria-label="Reveal answer ${i+1}"`:''}><span class="rank">${i+1}</span>${a.revealed?`<span class="answertext">${esc(a.text)}</span><span class="answerpoints">${a.points}</span>`:'<span class="masked" aria-hidden="true"></span>'}</${host?'button':'div'}>`).join('')}</div>
    <div class="strikes"><span class="strike-label">STRIKES</span>${[0,1,2].map(i=>`<span class="strike ${i<b.strikes?'on':''}" aria-label="${i<b.strikes?'Strike':'Unused strike'}">×</span>`).join('')}</div></div>
    <div class="stagefooter"><span>${b.awarded?'Round settled':esc(b.teams[b.active].name)+' is guessing'} ${b.strikes===3?' · Three strikes: switch teams for a steal':''}</span><span class="shortcuts"><span class="kbd">1–6</span> reveal <span class="kbd">X</span> strike <span class="kbd">U</span> undo</span></div></section>
    ${host?`<aside class="controls" aria-label="Host controls"><div class="panel"><h2>${icon('bolt')} Host controls <span class="live-tag">HOST</span></h2><p>The stage is yours. Ask the question and check each guess.</p><form id="guess-form"><label for="guess">Team's answer</label><input id="guess" name="guess" maxlength="120" autocomplete="off" placeholder="Type their guess…" ${b.awarded?'disabled':''}><button class="primary full" ${b.awarded?'disabled':''}>Check answer ${icon('arrow')}</button></form><button class="secondary full danger" data-action="strike" ${b.awarded?'disabled':''}>× &nbsp; Add a strike</button><div class="feedback" role="status">${b.feedback?esc(b.feedback.type==='hit'?`#${b.feedback.rank} · ${b.feedback.text}`:b.feedback.text):'Or click a tile to reveal it manually.'}</div><div class="sectionline"></div><label>Round multiplier</label><div class="multis">${[1,2,3].map(m=>`<button class="${b.multiplier===m?'selected':''}" data-action="multiplier" data-value="${m}" ${b.answers.some(a=>a.revealed)||b.awarded?'disabled':''}>${m}×</button>`).join('')}</div></div>
    <div class="panel timer-panel"><h2>60 seconds per answer</h2><p>Submit with Check answer or Enter. A timeout adds one strike and stops the clock.</p><div class="timer-controls"><button data-action="timer_start" ${b.awarded||b.answers.every(a=>a.revealed)||b.timer?.status==='running'?'disabled':''}>${b.timer?.status==='paused'?'Resume':'Start 60s'}</button><button data-action="timer_pause" ${b.timer?.status!=='running'?'disabled':''}>Pause</button><button data-action="timer_reset" ${b.awarded||b.answers.every(a=>a.revealed)?'disabled':''}>Reset</button></div><p class="micro">Only a new correct answer resets the minute. Wrong guesses keep the clock running. Start again after a timeout or team change.</p></div>
    <div class="panel"><h2>${icon('trophy')} Award team points</h2><p>Bank points for ${esc(b.teams[b.active].name)}, then select another team to guess the remaining answers.</p><button class="full primary" data-action="bank" ${b.awarded||b.bank<=0?'disabled':''}>Bank ${b.bank} points &amp; continue</button><p class="micro">Only Bank awards points. The current question stays open.</p><button class="full secondary" data-action="finish" ${b.awarded&&qnum===b.totalRounds?'disabled':''}>${b.awarded&&qnum===b.totalRounds?'Game finished':'Finish round'}</button><p class="micro">Clears ${b.bank} unawarded points. ${qnum<b.totalRounds?'Moves to the next question and selects the next team.':'Ends the game.'}</p><button class="full secondary" data-action="undo">↶ &nbsp; Undo last action</button></div><div class="help">${icon('info')}<span>Use the sidebar to collect responses, review rankings, and open the projector.</span></div></aside>`:''}</div>
    <footer class="bottom"><span>Made for a room full of opinions.</span><span>${host?'Host desk':'Audience screen'} &nbsp; / &nbsp; Survey guessing game</span></footer></main>`;
  document.getElementById('sound').onclick=async()=>{muted=!muted;try{localStorage.setItem('showdown-muted',String(muted))}catch(_){}if(!muted){audio ||= new (window.AudioContext||window.webkitAudioContext)();await audio.resume();tone(660,.1,0)}render(board)};
  document.getElementById('fullscreen').onclick=()=>{if(document.fullscreenElement)document.exitFullscreen();else document.documentElement.requestFullscreen().catch(()=>{})};
  document.querySelectorAll('[data-action]').forEach(el=>el.onclick=()=>{const {action,index,team,value}=el.dataset;send(action,action==='reveal'?{index:Number(index)}:action==='team'?{team:Number(team)}:action==='multiplier'?{value:Number(value)}:{})});
  document.getElementById('guess-form')?.addEventListener('submit',e=>{e.preventDefault();const input=document.getElementById('guess'),guess=input.value.trim();if(guess){send('guess',{guess});input.value=''}});
  const input=document.getElementById('guess');
  if(b.timer?.status==='expired'){
    if(input)input.disabled=true;
    document.querySelectorAll('[data-action="reveal"],[data-action="strike"],#guess-form button').forEach(el=>el.disabled=true);
  }
  if(input){input.value=savedDraft;if(focused&&!input.disabled){input.focus({preventScroll:true});input.setSelectionRange(selection??savedDraft.length,selection??savedDraft.length)}}
  updateClock();
  // Never replay old effects when a projector first opens or the iframe reconnects.
  if(lastEffect!==null&&b.feedback&&b.feedback.id!==lastEffect)effect(b.feedback);
  lastEffect=b.feedback?.id||'initial';
  resize();document.fonts?.ready.then(resize);
}
function updateClock(){
  const timer=board?.timer||{status:'idle',remaining:60};
  const remaining=timer.status==='running'?Math.max(0,Math.ceil((timer.deadline*1000-Date.now()-serverOffset)/1000)):Math.ceil(timer.remaining??60);
  const value=document.getElementById('clock-value'),state=document.getElementById('clock-state'),clock=document.getElementById('answer-clock');
  if(!value)return;
  value.textContent=Math.floor(remaining/60)+':'+String(remaining%60).padStart(2,'0');
  state.textContent=timer.status==='running'?(remaining?'Counting down':'Time is up'):timer.status==='paused'?'Paused':timer.status==='expired'?"Time's up · strike":'Ready';
  clock.classList.toggle('urgent',timer.status==='expired'||(timer.status==='running'&&remaining<=10));
  if(window.parent===window&&board?.host&&timer.status==='running'&&remaining===0)setTimeout(()=>preview('timer_expired',{}),0);
}
setInterval(updateClock,250);
function scoreboard(b){
  const bank=`<div class="bank"><small>Round bank</small><strong>${b.bank}</strong><span class="unit">POINTS</span></div>`;
  if(b.teams.length===2)return `<div class="scores">${team(b,0)}${bank}${team(b,1)}</div>`;
  return `<section class="multi-scoreboard" aria-label="Team scoreboard"><div class="scoreboard-heading"><div><h2>${b.teams.length} teams. One showdown.</h2><p>${b.host?'Select a team to guess or receive the bank.':esc(b.teams[b.active].name)+' is guessing.'}</p></div>${bank}</div><div class="team-grid">${b.teams.map((_,i)=>team(b,i)).join('')}</div></section>`;
}
function team(b,i){const t=b.teams[i],colors=['#ffb18e','#80d9cb','#8ecbff','#ffd27a','#b9dd90','#ffadb7','#91d8ed','#ede3c9','#e7bc89','#a4e6ba'];return `<${b.host?'button':'div'} class="team ${b.active===i?'active':''}" style="--team-color:${colors[i%colors.length]}" ${b.host?`data-action="team" data-team="${i}" aria-pressed="${b.active===i}" aria-label="Select ${esc(t.name)}"`:''}><div><small>${b.active===i?'Guessing now':'Team '+(i+1)}</small><span class="name">${esc(t.name)}</span></div><strong class="score">${t.score}</strong></${b.host?'button':'div'}>`}
function tone(freq,duration,delay,type='sine'){if(muted||!audio)return;const o=audio.createOscillator(),g=audio.createGain();o.type=type;o.frequency.value=freq;o.connect(g);g.connect(audio.destination);const t=audio.currentTime+delay;g.gain.setValueAtTime(0,t);g.gain.linearRampToValueAtTime(.16,t+.015);g.gain.exponentialRampToValueAtTime(.001,t+duration);o.start(t);o.stop(t+duration+.03)}
let flashTimer, animation;
function effect(f){
  if(f.type==='repeat'||f.type==='notice')return;
  const rank=f.rank||1, miss=f.type==='miss';
  if(miss){tone(110,.55,0,'sawtooth');tone(104,.55,0,'square')}
  else{const notes=rank===1?[523,659,784,1047]:rank===2?[523,659,880]:rank===3?[440,554,659]:[523,784];notes.forEach((n,i)=>tone(n,.28,i*.12))}
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(!miss&&(rank<=3||f.type==='award')&&!reduced)confetti(rank===1?130:rank===2?85:50);
  const el=document.getElementById('celebration');clearTimeout(flashTimer);
  el.innerHTML=`<div class="flash ${miss?'miss':''}">${miss?'×':f.type==='award'?(f.continued?'Points banked':'Round awarded'):rank===1?'#1 answer!':rank===2?'#2 · Crowd favourite':rank===3?'#3 · On the podium':'On the board'}<small>${esc(f.text)}</small></div>`;el.classList.add('show');flashTimer=setTimeout(()=>{el.classList.remove('show');el.innerHTML=''},miss?900:1600);
}
function confetti(n){const canvas=document.getElementById('confetti'),ctx=canvas.getContext('2d');canvas.width=innerWidth;canvas.height=innerHeight;cancelAnimationFrame(animation);const bits=Array.from({length:n},()=>({x:innerWidth/2,y:innerHeight*.4,vx:(Math.random()-.5)*16,vy:Math.random()*-12-3,r:Math.random()*6+3,c:['#ff4a1f','#ffd27a','#80d9cb','#eff0f1'][Math.floor(Math.random()*4)]}));let frame=0;function draw(){ctx.clearRect(0,0,canvas.width,canvas.height);bits.forEach(p=>{p.x+=p.vx;p.y+=p.vy;p.vy+=.2;ctx.fillStyle=p.c;ctx.fillRect(p.x,p.y,p.r,p.r*1.8)});if(frame++<150)animation=requestAnimationFrame(draw);else ctx.clearRect(0,0,canvas.width,canvas.height)}draw()}
window.addEventListener('message',e=>{if(e.source!==window.parent||e.data.type!=='streamlit:render')return;render(e.data.args.board)});
window.addEventListener('resize',()=>requestAnimationFrame(resize));new ResizeObserver(()=>resize()).observe(document.getElementById('app'));
document.addEventListener('keydown',e=>{if(!board?.host||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)||e.ctrlKey||e.metaKey||e.altKey)return;if(e.key>='1'&&e.key<='6'&&Number(e.key)<=board.answers.length){e.preventDefault();send('reveal',{index:Number(e.key)-1})}else if(e.key.toLowerCase()==='x')send('strike');else if(e.key.toLowerCase()==='u')send('undo')});
message('streamlit:componentReady',{apiVersion:1});
document.addEventListener('pointerdown',()=>{if(!muted){audio ||= new (window.AudioContext||window.webkitAudioContext)();audio.resume()}},{capture:true});
// Standalone preview is useful for visual checks; real sessions always use Python.
if(window.parent===window){
  let previewBoard={host:true,demo:true,teams:[{name:'Team Ember',score:0},{name:'Team Tide',score:0}],active:0,round:0,totalRounds:3,bank:0,strikes:0,multiplier:1,awarded:false,question:'Name something people do first when they get home.',respondents:100,answers:Array.from({length:6},()=>({revealed:false,text:'',points:null})),feedback:null};
  const previewOptions=new URLSearchParams(location.search), previewCount=Number(previewOptions.get('teams'));
  if(Number.isInteger(previewCount)&&previewCount>=2&&previewCount<=10){
    previewBoard.teams=Array.from({length:previewCount},(_,i)=>({name:'Team '+(i+1),score:i*15}));
    previewBoard.active=previewCount-1;
  }
  if(previewOptions.get('screen')==='1')previewBoard.host=false;
  const readyTimer=()=>({id:crypto.randomUUID(),status:'idle',remaining:60,deadline:null});
  previewBoard.timer=readyTimer();
  window.preview=(action,payload={})=>{
    const b=structuredClone(board||previewBoard),now=Date.now()/1000,wasRunning=b.timer?.status==='running';
    const texts=['Take off shoes','Check their phone','Get a snack','Change clothes','Watch TV','Take a shower'],points=[34,23,18,12,8,5];
    if(action==='timer_start'&&!wasRunning){const seconds=b.timer.status==='paused'?b.timer.remaining:60;b.timer={...b.timer,status:'running',remaining:seconds,deadline:now+seconds}}
    if(action==='timer_pause'&&wasRunning)b.timer={...b.timer,status:'paused',remaining:Math.max(0,b.timer.deadline-now),deadline:null};
    if(action==='timer_reset')b.timer=readyTimer();
    if(action==='team'){b.active=payload.team;b.timer=readyTimer()}
    if(action==='multiplier')b.multiplier=payload.value;
    if(action==='reveal'&&!b.answers[payload.index].revealed){const i=payload.index;b.answers[i]={revealed:true,text:texts[i],points:points[i]};b.bank+=points[i]*b.multiplier;b.feedback={type:'hit',rank:i+1,text:texts[i],id:crypto.randomUUID()};b.timer=readyTimer();if(wasRunning&&!b.answers.every(a=>a.revealed))b.timer={...b.timer,status:'running',deadline:now+60}}
    if(action==='strike'||(action==='timer_expired'&&wasRunning)){b.strikes=Math.min(3,b.strikes+1);b.feedback={type:'miss',text:action==='timer_expired'?"Time's up! No answer submitted — strike.":'Not on the board',id:crypto.randomUUID()};if(action==='timer_expired')b.timer={...b.timer,status:'expired',remaining:0,deadline:null};else if(wasRunning&&b.strikes>=3)b.timer={...b.timer,status:'paused',remaining:Math.max(0,b.timer.deadline-now),deadline:null}}
    if(action==='bank'&&!b.awarded&&b.bank>0){const points=b.bank;b.teams[b.active].score+=points;b.bank=0;b.strikes=0;b.timer=readyTimer();b.feedback={type:'award',continued:true,text:points+' points banked. Select the next team to continue.',id:crypto.randomUUID()}}
    if(action==='finish'){const discarded=b.bank;b.bank=0;b.strikes=0;b.timer=readyTimer();if(b.round+1<b.totalRounds){b.round++;b.active=(b.active+1)%b.teams.length;b.answers=b.answers.map(()=>({revealed:false,text:'',points:null}));b.awarded=false}else b.awarded=true;b.feedback={type:'notice',text:discarded+' unawarded points cleared.',id:crypto.randomUUID()}}
    previewBoard=b;render(b);
  };render(previewBoard);
}
