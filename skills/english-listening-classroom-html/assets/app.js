'use strict';
const D=JSON.parse(document.getElementById('lesson-data').textContent),$=id=>document.getElementById(id),audio=$('audio');
const state={group:1,focus:null,revealed:new Set(),stems:new Set(),view:'evidence',chinese:false,rate:1,loop:false,scale:0};
let current=null,queue=[],queueIndex=0,token=0,finished=false,advancing=false,ticker=0;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const group=()=>D.groups[state.group-1],question=id=>D.questions[id-1];
const fmt=n=>{n=Math.max(0,Math.floor(Number(n)||0));return Math.floor(n/60)+':'+String(n%60).padStart(2,'0')};
function status(s,error=false){$('status').textContent=s;$('status').classList.toggle('error',error)}
function renderNav(){ $('nav').innerHTML=D.groups.map(g=>`<button data-group="${g.id}" class="${g.id>10?'long ':''}${g.id===state.group?'active':''}" aria-pressed="${g.id===state.group}" aria-label="${g.id<=10?'短对话第'+g.id+'题':'第'+g.qids[0]+'至'+g.qids.at(-1)+'题'}">${g.id<=10?g.id:g.qids[0]+'–'+g.qids.at(-1)}</button>`).join(''); }
function renderQuestions(){
 const g=group();$('questions').classList.toggle('single',g.id<=10);
 $('questions').innerHTML=g.qids.map(id=>{const q=question(id),shown=state.revealed.has(id);return `<article class="question ${state.focus===id?'selected':''}" data-question="${id}"><div class="question-head"><button class="num quiet" data-focus="${id}" aria-label="查看第${id}题依据">${id}</button>${shown?`<span class="answer">答案 ${q.answer}</span>`:''}<div class="qactions"><button data-hear="${id}">听问题</button><button class="quiet" data-stem="${id}" aria-expanded="${state.stems.has(id)}">${state.stems.has(id)?'收起问题':'看问题'}</button><button data-reveal="${id}" ${shown?'':'class="primary"'}>${shown?'查看依据':'揭示本题'}</button></div></div>${state.stems.has(id)?`<p class="stem">${esc(q.stem)}</p>`:''}<div class="options">${q.options.map((o,i)=>`<div class="option ${shown&&'ABCD'[i]===q.answer?'correct':''}"><span class="letter">${'ABCD'[i]}.</span><span>${esc(o)}</span></div>`).join('')}</div></article>`}).join('');
}
function marked(ev){const a=ev.text.indexOf(ev.mark);return a<0?esc(ev.text):esc(ev.text.slice(0,a))+'<mark>'+esc(ev.mark)+'</mark>'+esc(ev.text.slice(a+ev.mark.length))}
function renderStudy(){
 $('evidence-tab').classList.toggle('active',state.view==='evidence');$('text-tab').classList.toggle('active',state.view==='text');
 $('evidence-tab').setAttribute('aria-pressed',state.view==='evidence');$('text-tab').setAttribute('aria-pressed',state.view==='text');
 $('cn-toggle').hidden=state.view!=='text';$('cn-toggle').textContent=state.chinese?'收起中文':'中文';$('cn-toggle').setAttribute('aria-pressed',state.chinese);
 $('study-label').textContent=state.view==='text'?'完整原文':'关键句';
 if(state.view==='text'){$('study-body').innerHTML=`<div class="transcript">${group().paragraphs.map((p,i)=>`<p class="${group().id===13?'dialogue':''}">${esc(p)}</p>${state.chinese?`<p class="cn">${esc(group().chinese[i])}</p>`:''}`).join('')}</div>`;return}
 if(!state.focus||!state.revealed.has(state.focus)){$('study-body').innerHTML='<div class="empty"><h3>先听，再找依据。</h3><p>点击左侧“揭示本题”，<br>这里会显示关键句和简要讲解。</p></div>';return}
 const q=question(state.focus);
 let extra='';
 if(q.facts)extra='<div class="extra"><dl class="facts">'+q.facts.map(([term,meaning])=>'<dt>'+esc(term)+'</dt><dd>'+esc(meaning)+'</dd>').join('')+'</dl></div>';
 $('study-body').innerHTML=`<div class="evidence-meta"><h3>第 ${q.id} 题 · ${q.answer}</h3><button class="primary" data-evidence="${q.id}">重听关键句</button></div>${q.evidence.map(ev=>`<p class="quote">${marked(ev)}</p>`).join('')}<div class="explanation"><p>${esc(q.explanation)}</p></div>${extra}`;
}
function render(){renderNav();renderQuestions();renderStudy();$('group-title').textContent=state.group<=10?'短对话 · 第 '+state.group+' 题':(['短文一','短文二','长对话'][state.group-11]+' · 第 '+group().qids[0]+'–'+group().qids.at(-1)+' 题');}
function sourceAudio(kind,qid){const g=group();if(kind==='question'){const qa=question(qid).questionAudio;return qa.src?{src:qa.src,ranges:[[0,qa.duration]]}:{src:g.audio.src,ranges:[qa.range]}}
 if(kind==='evidence')return {src:g.audio.src,ranges:question(qid).evidence.map(ev=>ev.range)};
 return {src:g.audio.src,ranges:[[0,g.audio.duration]]};}
function stop(){token++;audio.pause();cancelAnimationFrame(ticker);queue=[];current=null;finished=false;state.loop=false;advancing=false;$('loop').disabled=true;$('loop').setAttribute('aria-pressed','false');$('play').textContent='播放本篇';$('seek').value=0;$('time').textContent='0:00 / '+fmt(group().audio.duration)}
function currentRange(){return queue[queueIndex]||[0,group().audio.duration]}
function progress(){const [a,b]=currentRange();let pos=Math.min(b,Math.max(a,audio.currentTime));$('seek').value=String(Math.round(1000*(pos-a)/(b-a)));$('time').textContent=fmt(pos-a)+' / '+fmt(b-a)}
async function playSafe(t){try{await audio.play();if(t!==token)return; $('play').textContent='暂停';cancelAnimationFrame(ticker);tick()}catch(e){if(t===token){$('play').textContent='继续播放';status('音频未能播放，请再次点击播放；也可用 Chrome 或 Edge 打开。',true)}}}
async function start(kind,qid){
 const t=++token;audio.pause();cancelAnimationFrame(ticker);const src=sourceAudio(kind,qid);queue=src.ranges;queueIndex=0;finished=false;advancing=false;
 if(kind!=='evidence')state.loop=false;
 current={kind,qid};$('loop').disabled=kind!=='evidence';$('loop').setAttribute('aria-pressed',state.loop);
 status(kind==='main'?'正在播放本篇材料':kind==='question'?'正在听第 '+qid+' 题的问题':'正在重听第 '+qid+' 题关键句'+(queue.length>1?' · 多处依据依次播放':''));
 if(audio.getAttribute('src')!==src.src){
  audio.src=src.src;
  if(audio.readyState<1)await new Promise(resolve=>{audio.addEventListener('loadedmetadata',resolve,{once:true});audio.addEventListener('error',resolve,{once:true})});
 }
 if(t!==token)return;
 audio.playbackRate=state.rate;audio.currentTime=queue[0][0];progress();await playSafe(t);
}
function tick(){if(audio.paused)return;progress();if(!advancing&&audio.currentTime>=currentRange()[1]-.035){advance();return}ticker=requestAnimationFrame(tick)}
function advance(){if(advancing||!current)return;advancing=true;audio.pause();cancelAnimationFrame(ticker);
 if(queueIndex+1<queue.length)queueIndex++;
 else if(current.kind==='evidence'&&state.loop)queueIndex=0;
 else{finished=true;advancing=false;$('play').textContent='重新播放';$('seek').value=1000;status('播放结束'+(current.kind==='main'?'；可揭示题目，或从头重听。':'；点击“从头重听”回到本篇。'));return}
 audio.currentTime=queue[queueIndex][0];advancing=false;playSafe(token);
}
audio.addEventListener('ended',()=>{if(!finished)advance()});audio.addEventListener('error',()=>status('音频加载失败。请重新打开文件，或使用 Chrome / Edge。',true));
$('play').onclick=()=>{if(!current){start('main');return}if(!audio.paused){audio.pause();cancelAnimationFrame(ticker);$('play').textContent='继续播放';status('已暂停');return}if(finished){start(current.kind,current.qid);return}playSafe(token);status('继续播放')};
$('restart').onclick=()=>start('main');
$('seek').addEventListener('input',()=>{if(!current){const src=sourceAudio('main');audio.src=src.src;queue=src.ranges;queueIndex=0;current={kind:'main'};audio.playbackRate=state.rate}const [a,b]=currentRange();audio.currentTime=a+(b-a)*Number($('seek').value)/1000;finished=false;progress();$('play').textContent=audio.paused?'继续播放':'暂停'});
$('loop').onclick=()=>{if(current?.kind!=='evidence')return;state.loop=!state.loop;$('loop').setAttribute('aria-pressed',state.loop);status(state.loop?'关键句循环已开启':'关键句循环已关闭');if(finished&&state.loop)start(current.kind,current.qid)};
document.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const a=b.dataset;
 if(a.group){state.group=Number(a.group);state.focus=null;state.view='evidence';state.chinese=false;stop();render();$('questions').scrollTop=0;$('study-body').scrollTop=0;status('已切换材料；点击播放本篇开始。')}
 if(a.reveal){state.focus=Number(a.reveal);state.revealed.add(state.focus);state.view='evidence';renderQuestions();renderStudy();$('study-body').scrollTop=0}
 if(a.focus){state.focus=Number(a.focus);state.view='evidence';renderQuestions();renderStudy()}
 if(a.stem){const id=Number(a.stem);state.stems.has(id)?state.stems.delete(id):state.stems.add(id);renderQuestions()}
 if(a.hear)start('question',Number(a.hear));if(a.evidence)start('evidence',Number(a.evidence));
 if(a.rate){state.rate=Number(a.rate);audio.playbackRate=state.rate;document.querySelectorAll('[data-rate]').forEach(x=>{x.classList.toggle('active',Number(x.dataset.rate)===state.rate);x.setAttribute('aria-pressed',Number(x.dataset.rate)===state.rate)});status('播放速度 '+state.rate.toFixed(1)+'×')}
});
$('evidence-tab').onclick=()=>{state.view='evidence';renderStudy()};$('text-tab').onclick=()=>{state.view='text';renderStudy();$('study-body').scrollTop=0};$('cn-toggle').onclick=()=>{state.chinese=!state.chinese;renderStudy()};
function size(delta){state.scale=Math.max(-2,Math.min(4,state.scale+delta));applySize()}
function applySize(){const base=innerWidth<=520?[20,23,19]:innerWidth<=1400?[22,25,20]:[26,29,23];['--reading','--clue','--cn'].forEach((k,i)=>document.documentElement.style.setProperty(k,(base[i]+state.scale*2)+'px'));$('smaller').disabled=state.scale===-2;$('larger').disabled=state.scale===4}
$('smaller').onclick=()=>size(-1);$('larger').onclick=()=>size(1);window.addEventListener('resize',applySize);
$('fullscreen').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen()}catch(e){status('此浏览器未启用全屏，可使用浏览器菜单进入全屏。')}};document.addEventListener('fullscreenchange',()=>{$('fullscreen').textContent=document.fullscreenElement?'退出全屏':'全屏'});
$('reset').onclick=()=>{state.group=1;state.focus=null;state.revealed.clear();state.stems.clear();state.view='evidence';state.chinese=false;state.rate=1;state.scale=0;audio.playbackRate=1;stop();render();applySize();document.querySelectorAll('[data-rate]').forEach(b=>{b.classList.toggle('active',b.dataset.rate==='1');b.setAttribute('aria-pressed',b.dataset.rate==='1')});$('questions').scrollTop=0;status('课堂已重置；所有答案和原文已隐藏。')};
$('about').onclick=()=>$('about-dialog').showModal();$('close-about').onclick=()=>$('about-dialog').close();
render();applySize();$('time').textContent='0:00 / '+fmt(group().audio.duration);document.querySelectorAll('[data-rate]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.rate==='1'));
