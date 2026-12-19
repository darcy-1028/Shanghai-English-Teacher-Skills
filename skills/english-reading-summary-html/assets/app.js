'use strict';
const BASE=document.documentElement.outerHTML;
const $=id=>document.getElementById(id), D=JSON.parse($('lesson-data').textContent);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const copy=x=>JSON.parse(JSON.stringify(x));
const seed=JSON.parse($('prep-seed').textContent), STORE='reading-demo-prep-'+seed.bundle;
let prep=copy(seed),storageOK=true;
try{const saved=JSON.parse(localStorage.getItem(STORE)||'null');if(saved&&saved.version===1&&saved.bundle===seed.bundle&&saved.phrases&&saved.notes)prep=saved;}catch{storageOK=false;}
prep.drafts=prep.drafts||{};prep.phrases=prep.phrases||{};prep.notes=prep.notes||{};
const fresh=()=>({section:'A',current:{A:36,B:40,C:43,S:47,T:52},choices:{},revealed:new Set(),located:new Set(),mastered:new Set(),outline:false,evidenceMode:'current',showPhrases:true,translations:false,sum:{step:0,structure:new Set(),core:false,detail:false,rewrite:new Set(),official:false,model:false},trSteps:{},trFull:{}});
let state=fresh(),selection=null;const prepUndo={};
const sec=()=>D.sections.find(s=>s.id===state.section), q=()=>sec()?.questions.find(x=>x.id===state.current[state.section]);
const tr=()=>D.translations.find(x=>x.id===state.current.T);
const btn=(id,text,active=false)=>`<button id="${id}" ${active?'class="active"':''} aria-pressed="${active}">${text}</button>`;
const flip=(set,id)=>set.has(id)?set.delete(id):set.add(id);
const words=s=>s.trim()?s.trim().split(/\s+/).filter(x=>/[\p{L}\p{N}]/u.test(x)).length:0;
function save(){try{localStorage.setItem(STORE,JSON.stringify(prep));storageOK=true;$('save-status').textContent='✓ 课前内容已保存在本浏览器 · 换电脑请导出 HTML';}catch{storageOK=false;$('save-status').textContent='当前浏览器无法自动保存。请导出已备课 HTML，避免关闭后丢失。';}}
function on(id,fn){const el=$(id);if(el)el.onclick=fn;}
function phrases(){return prep.phrases[state.section]||[];}
function checkpoint(){(prepUndo[state.section]??=[]).push(copy(phrases()));}
function renderPrep(){const enabled=state.section!=='T';$('prep').hidden=!enabled;if(!enabled)return;
 $('phrase-input').value=prep.drafts[state.section]||'';
 $('prep-count').textContent=`　${phrases().length} 项`;
 $('phrase-toggle').textContent=state.showPhrases?'隐藏备课高亮':'显示备课高亮';$('phrase-toggle').setAttribute('aria-pressed',state.showPhrases);
 $('phrase-undo').disabled=!(prepUndo[state.section]?.length);
 $('phrase-list').innerHTML=phrases().length?phrases().map((x,i)=>`<div class="phrase-row"><span>${esc(x.text)}<small class="hint"> · ${x.mode==='selection'?'选中 1 处':x.hits.length+' 处'}</small></span><button data-del="${i}" aria-label="删除词组 ${esc(x.text)}">删除</button></div>`).join(''):'<p class="hint">本篇尚未添加词组。课前准备后，可整篇展示或暂时隐藏。</p>';
 $('phrase-list').querySelectorAll('[data-del]').forEach(b=>b.onclick=()=>{checkpoint();phrases().splice(+b.dataset.del,1);save();renderPrep();renderPaper();});
}
function addBatch(){const entries=$('phrase-input').value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);if(!entries.length){$('match-status').textContent='请先输入词组，每行一个。';return;}
 checkpoint();const list=prep.phrases[state.section]??=[],messages=[];
 for(const text of [...new Set(entries)]){
  if(list.some(x=>x.mode==='all'&&x.text.toLowerCase()===text.toLowerCase())){messages.push(`${text}：已添加`);continue;}
  const pattern=text.split(/\s+/).map(x=>x.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('\\s+'),re=new RegExp(pattern,'gi'),hits=[];
  sec().paragraphs.forEach((p,i)=>{for(const m of p.matchAll(re)){const start=m.index,end=start+m[0].length;if(/[A-Za-z0-9]/.test(m[0][0])&&/[A-Za-z0-9]/.test(p[start-1]||''))continue;if(/[A-Za-z0-9]/.test(m[0].at(-1))&&/[A-Za-z0-9]/.test(p[end]||''))continue;if(/\[\[\d+\]\]/.test(m[0]))continue;hits.push({p:i,start,end});}});
  if(hits.length)list.push({text,mode:'all',hits});messages.push(`${text}：${hits.length?hits.length+' 处':'未找到，请检查原文形式'}`);
 }
 save();renderPrep();renderPaper();$('match-status').textContent=messages.join('；');
}
document.addEventListener('selectionchange',()=>{const sel=getSelection();if(!sel||sel.isCollapsed||sel.rangeCount===0)return;const range=sel.getRangeAt(0),node=range.commonAncestorContainer,el=node.nodeType===1?node:node.parentElement,block=el?.closest('.textblock');if(!block||!block.contains(range.startContainer)||!block.contains(range.endContainer))return;
 if(el.closest('.gap')||range.cloneContents().querySelector('.gap')){selection={error:'请只选择原文词组，不要跨过填空按钮。'};return;}
 const before=range.cloneRange();before.selectNodeContents(block);before.setEnd(range.startContainer,range.startOffset);const fragment=before.cloneContents();fragment.querySelectorAll('.gap').forEach(g=>{g.textContent='[['+g.dataset.gap+']]';});const start=fragment.textContent.length,text=range.toString();selection={section:state.section,p:+block.dataset.p,start,end:start+text.length,text};
});
function addSelection(){if(!selection||selection.section!==state.section){$('match-status').textContent=selection?.error||'请在当前篇目的同一段原文中选中文字，再点击此按钮。';return;}const {p,start,end,text}=selection;if(sec().paragraphs[p].slice(start,end)!==text){$('match-status').textContent='原文已更新，请重新选择词组。';return;}
 if(phrases().some(x=>x.hits.some(h=>h.p===p&&h.start===start&&h.end===end))){$('match-status').textContent='该处已高亮。';return;}
 checkpoint();(prep.phrases[state.section]??=[]).push({text,mode:'selection',hits:[{p,start,end}]});selection=null;save();renderPrep();renderPaper();$('match-status').textContent='已加入选中位置。';getSelection()?.removeAllRanges();
}
function visibleEvidence(){if(!q()||state.evidenceMode==='hidden')return [];return sec().questions.filter(x=>state.located.has(x.id)&&(state.evidenceMode==='all'||x.id===q().id));}
function evidenceColor(id){return sec().questions.findIndex(x=>x.id===id)%4;}
function rangesFor(p,text){const rr=[];if(state.showPhrases)for(const x of phrases())for(const h of x.hits)if(h.p===p)rr.push({...h,cls:'prep-mark'});
 for(const item of visibleEvidence())for(const e of item.evidence)if(e.paragraph===p+1){const start=text.indexOf(e.quote);if(start>=0)rr.push({start,end:start+e.quote.length,cls:'evidence-mark ev'+evidenceColor(item.id)+(item.id===q().id?' ev-current current-ev'+evidenceColor(item.id):''),qid:item.id});}
 if(state.section==='U')for(const type of ['core','detail'])if(state.sum[type])for(const quote of D.summary[type][p]){const start=text.indexOf(quote);if(start>=0)rr.push({start,end:start+quote.length,cls:type+'-mark'});}
 return rr;
}
function highlighted(text,ranges,offset=0){const ends=[0,text.length];for(const r of ranges){ends.push(Math.max(0,Math.min(text.length,r.start-offset)),Math.max(0,Math.min(text.length,r.end-offset)));}const points=[...new Set(ends)].sort((a,b)=>a-b);let html='';for(let i=0;i<points.length-1;i++){const a=points[i],b=points[i+1],classes=[...new Set(ranges.filter(r=>r.start<a+offset+1&&r.end>b+offset-1).map(r=>r.cls))];const part=esc(text.slice(a,b));html+=classes.length?`<mark class="${classes.join(' ')}">${part}</mark>`:part;}return html;}
function paragraphHTML(text,p){const rr=rangesFor(p,text);let body='',at=0;for(const m of text.matchAll(/\[\[(\d+)\]\]/g)){body+=highlighted(text.slice(at,m.index),rr,at);const n=+m[1],item=sec().questions.find(x=>x.id===n),shown=state.revealed.has(n);body+=`<button class="gap ${q()?.id===n?'current':''} ${shown?'filled':''}" data-gap="${n}" id="blank-${n}"><b>${n}</b> ${shown?esc(item.answer+' · '+item.options.find(x=>x.letter===item.answer).text):esc(state.choices[n]?'已选 '+state.choices[n]:'____________')}</button>`;at=m.index+m[0].length;}body+=highlighted(text.slice(at),rr,at);
 const heading=state.section==='B'&&['About this camp','Sample schedule','The camp format','Experienced instructors'].includes(text);
 return `<section class="paragraph" id="p-${p+1}"><span class="paranum">P${p+1}</span><div><p class="textblock ${heading?'lesson-heading':''} ${state.section==='B'&&text.startsWith('Monday —')?'schedule-text':''}" data-p="${p}">${body}</p>${visibleEvidence().filter(x=>x.evidence.some(e=>e.paragraph===p+1)).length?`<div class="evidence-badges" aria-label="本段证据对应题号">${visibleEvidence().filter(x=>x.evidence.some(e=>e.paragraph===p+1)).map(x=>`<button class="ev-badge ev-color${evidenceColor(x.id)}" data-evidence-question="${x.id}">第 ${x.id} 题 ↗</button>`).join('')}</div>`:''}</div></section>`;
}
function renderPaper(){if(state.section==='T'){renderTranslationPaper();scheduleInk();return;}
 const s=sec();$('title').textContent=s.title;$('subtitle').textContent=s.subtitle;$('sectionletter').textContent=s.id==='S'?'4/6':s.id==='U'?'51':s.id;$('articlelabel').textContent=s.id==='U'?'SUMMARY WRITING':s.id==='S'?'GAP-FILL READING':'READING COMPREHENSION';
 $('sourcehint').textContent=s.id==='U'?'概要写作：用自己的语言概括，不超过 60 词':s.id==='S'?'六选四：每句只用一次，有两句多余':'阅读理解：选择最符合原文信息的一项';
 $('readingprogress').textContent=s.id==='U'?`第 ${state.sum.step+1} 步 / 4`:`本篇已讲 ${s.questions.filter(x=>state.revealed.has(x.id)).length} / ${s.questions.length} · 已掌握 ${s.questions.filter(x=>state.mastered.has(x.id)).length}`;
 $('papercontrols').innerHTML=btn('outline',state.outline?'收起篇章结构':'篇章结构',state.outline)+(s.id==='U'?btn('core',state.sum.core?'隐藏核心信息':'显示核心信息',state.sum.core)+btn('detail',state.sum.detail?'隐藏可删细节':'显示可删细节',state.sum.detail):btn('ev-current','只看本题',state.evidenceMode==='current')+btn('ev-all','总览已揭示证据',state.evidenceMode==='all')+btn('ev-hidden','隐藏证据',state.evidenceMode==='hidden')+btn('clear-evidence','清除本题证据'));
 on('ev-current',()=>{state.evidenceMode='current';renderPaper();});on('ev-all',()=>{state.evidenceMode='all';renderPaper();});on('ev-hidden',()=>{state.evidenceMode='hidden';renderPaper();});on('outline',()=>{state.outline=!state.outline;renderPaper();});on('core',()=>{state.sum.core=!state.sum.core;renderPaper();});on('detail',()=>{state.sum.detail=!state.sum.detail;renderPaper();});on('clear-evidence',()=>{state.located.delete(q().id);render();});
 $('paper-content').innerHTML=(state.outline?`<div id="outlinebox">${esc(s.overview)}</div>`:'')+`<div id="passage" lang="en">${s.id==='B'&&D.campImage?`<img class="camp-image" src="${D.campImage}" alt="原卷夏令营图片：学生使用电脑进行三维建模">`:''}${s.paragraphs.map(paragraphHTML).join('')}</div>`+(s.id==='U'?'<div class="legend"><span>绿色：核心信息</span><span>灰红删除线：可删例子</span><span>黄色：教师词组</span></div>':'')+(s.id==='S'&&s.questions.every(x=>state.revealed.has(x.id))?`<div id="unused"><h3>多余选项 A、B</h3><p>${esc(s.unused)}</p></div>`:'')+`<p class="source-foot">${s.id==='U'?'第 51 题 · 原文四段完整保留。':s.id==='B'?'原卷第 6 页广告：文字、图片与五日日程按阅读顺序重排。':'原卷文字保留；段号仅用于课堂定位。'}</p>`;
 document.querySelectorAll('[data-evidence-question]').forEach(b=>b.onclick=()=>{openQuestion(+b.dataset.evidenceQuestion);document.querySelector('.questionpanel').scrollIntoView({block:'start'});});document.querySelectorAll('[data-gap]').forEach(b=>b.onclick=()=>openQuestion(+b.dataset.gap));scheduleInk();
}
function renderReading(){document.querySelector('.questionpanel').setAttribute('data-qcolor',evidenceColor(q().id));const s=sec(),item=q(),revealed=state.revealed.has(item.id),choice=state.choices[item.id];let duplicates=s.id==='S'?s.questions.filter(x=>x.id!==item.id&&state.choices[x.id]&&state.choices[x.id]===choice):[];
 $('panel-content').innerHTML=`<div class="paneltop"><span>${esc(s.id==='S'?'六选四':'阅读 '+s.id)} · ${item.id}</span><div class="row"><button id="prev" ${item.id===36?'disabled':''} aria-label="上一题">←</button><button id="next" ${item.id===50?'disabled':''} aria-label="下一题">→</button></div></div><div class="questionnav">${s.questions.map(x=>`<button data-q="${x.id}" class="${x.id===item.id?'active':''}" aria-pressed="${x.id===item.id}">${x.id}${state.mastered.has(x.id)?' ✓':''}</button>`).join('')}</div><div class="questiontitle"><strong>${item.id}</strong><div><span>${esc(item.type)}</span><p>${s.id==='S'?'空前与空后，同时检查':'原文依据 → 选项对应'}</p></div></div><p id="stem" lang="en">${esc(item.stem)}</p><p id="selectionstatus">${choice?'你选择了 '+choice:'先选一项；答案与解析暂不显示。'}${duplicates.length?' · 注意：第 '+duplicates.map(x=>x.id).join('、')+' 空也选了 '+choice+'，每句只能用一次。':''}</p><div id="options">${item.options.map(o=>`<div class="option ${choice===o.letter?'selected':''} ${revealed&&item.answer===o.letter?'correct':''} ${revealed&&choice===o.letter&&choice!==item.answer?'incorrect':''}"><button class="optionpick" data-option="${o.letter}" aria-pressed="${choice===o.letter}"><span class="letter">${o.letter}</span><span class="optionbody" lang="en">${esc(o.text)}</span>${choice===o.letter?'<span class="picked">已选</span>':''}</button>${revealed?`<div class="optionwhy"><strong>${item.answer===o.letter?'✓ 正确':esc(o.tag||'证据比较')}</strong> · ${esc(o.why)}</div>`:''}</div>`).join('')}</div><div class="actions"><button id="locate">1 定位关键句</button><button id="reveal" class="primary">${revealed?'2 收起答案与解析':'2 揭晓与选项解析'}</button></div>${state.located.has(item.id)?`<div id="evidencepanel"><div class="sectionheading"><h4>原文证据</h4>${btn('evidencetrans',state.translations?'隐藏关键句译文':'显示关键句译文',state.translations)}</div>${item.evidence.map(e=>`<div class="evidence"><button class="evidencelink" data-evidence="${e.paragraph}">P${e.paragraph} · ${esc(e.role)} ↗</button><p lang="en">${esc(e.quote)}</p>${state.translations?`<p class="translation">${esc(e.translation)}</p>`:''}</div>`).join('')}</div>`:''}${revealed?`<div id="solution"><div class="answerline"><small>参考答案</small><strong>${item.answer}</strong></div><h4>${s.id==='S'?'上下文怎样接起来':'推导路径'}</h4><p id="reason">${esc(item.analysis)}</p><div class="method"><h4>带走一个方法</h4><p id="method">${esc(item.method)}</p></div></div>`:''}<button id="master" aria-pressed="${state.mastered.has(item.id)}">${state.mastered.has(item.id)?'✓ 已掌握 · 点击取消':'标记已掌握'}</button><p class="keyboard">方向键 ← → 可切题；备课输入时不会切题。</p>`;
 document.querySelectorAll('[data-q]').forEach(b=>b.onclick=()=>openQuestion(+b.dataset.q));document.querySelectorAll('[data-option]').forEach(b=>b.onclick=()=>{state.choices[item.id]=b.dataset.option;render();});
 on('prev',()=>openQuestion(item.id-1));on('next',()=>openQuestion(item.id+1));on('locate',()=>{state.evidenceMode='current';state.located.add(item.id);render();$('p-'+item.evidence[0].paragraph)?.scrollIntoView({block:'center',behavior:'auto'});});on('reveal',()=>{flip(state.revealed,item.id);if(state.revealed.has(item.id)){state.evidenceMode='current';state.located.add(item.id);}render();});on('master',()=>{flip(state.mastered,item.id);render();});on('evidencetrans',()=>{state.translations=!state.translations;render();});document.querySelectorAll('[data-evidence]').forEach(b=>b.onclick=()=>$('p-'+b.dataset.evidence)?.scrollIntoView({block:'center',behavior:'auto'}));
}
function renderSummary(){const su=state.sum, data=D.summary;let body='';
 if(su.step===0)body=`<p class="hint">先读每段，再点击对应段落，揭示它在全文中的作用。</p>${data.structure.map((x,i)=>`<div class="teaching-note">${btn('structure-'+i,'P'+(i+1)+' · '+(su.structure.has(i)?'收起段落作用':'这段在做什么？'),su.structure.has(i))}${su.structure.has(i)?`<p>${esc(x)}</p>`:''}</div>`).join('')}`;
 if(su.step===1)body='<h4>保留做法与效果</h4><p>每天十分钟是做法，更容易坚持阅读是效果。公交车上、午饭后都是实例，可以删去。</p>';
 if(su.step===2)body=`<p class="hint">每个要点独立展开，先让学生尝试改写。</p>${data.rewrites.map((r,i)=>`<div class="teaching-note"><p class="english">${esc(r[0])}</p>${btn('rewrite-'+i,su.rewrite.has(i)?'收起改写':'展示改写与理由',su.rewrite.has(i))}${su.rewrite.has(i)?`<p class="english">→ ${esc(r[1])}</p><p>${esc(r[2])}</p>`:''}</div>`).join('')}`;
 if(su.step===3)body=`<div class="row">${btn('official',su.official?'收起试卷参考答案':'试卷参考答案',su.official)}${btn('model',su.model?'收起课堂示范稿':'课堂示范稿',su.model)}</div>${su.official?`<div class="sample"><div class="step-label">试卷参考答案 · ${words(data.official)} 词 · 原文照录</div><p class="english">${esc(data.official)}</p><p class="notice">${esc(data.note)}</p></div>`:''}${su.model?`<div class="sample"><div class="step-label">课堂示范稿 · ${words(data.model.map(x=>x.text).join(' '))} 词 · 教学编写</div>${data.model.map(x=>`<p class="english">${esc(x.text)}</p><p class="hint">↳ ${esc(x.point)}</p>`).join('')}</div>`:''}<h4>成文自查</h4><div class="checklist">${['要点覆盖完整','使用自己的表达','逻辑与限定条件准确','不超过 60 词'].map((x,i)=>`<label><input type="checkbox" id="check-${i}">${x}</label>`).join('')}</div>`;
 $('panel-content').innerHTML=`<div class="step-label">SUMMARY / 第 51 题</div><h2>从四段原文，到一段概要。</h2><div class="stage-nav">${['1 读懂结构','2 筛选要点','3 改写与合并','4 展示成文'].map((x,i)=>`<button data-stage="${i}" class="${su.step===i?'active':''}" aria-pressed="${su.step===i}">${x}</button>`).join('')}</div>${body}<div class="row"><button id="sum-prev" ${su.step===0?'disabled':''}>← 上一步</button><button id="sum-next" ${su.step===3?'disabled':''}>下一步 →</button></div><details id="draft-details"><summary>课堂试写框 · 自动保存</summary><label class="fieldlabel" for="summary-draft">输入或粘贴英文概要</label><textarea id="summary-draft" spellcheck="false" lang="en">${esc(prep.summaryDraft||'')}</textarea><p id="word-count" class="status"></p><p class="hint">以空白分隔计词，连字符词计 1 词；仅作课堂计数，不自动评分。</p></details>`;
 document.querySelectorAll('[data-stage]').forEach(b=>b.onclick=()=>{su.step=+b.dataset.stage;render();});on('sum-prev',()=>{su.step--;render();});on('sum-next',()=>{su.step++;render();});data.structure.forEach((x,i)=>on('structure-'+i,()=>{flip(su.structure,i);renderSummary();scheduleInk();if(su.structure.has(i))$('p-'+(i+1))?.scrollIntoView({block:'center'});}));data.rewrites.forEach((x,i)=>on('rewrite-'+i,()=>{flip(su.rewrite,i);renderSummary();scheduleInk();}));on('official',()=>{su.official=!su.official;renderSummary();scheduleInk();});on('model',()=>{su.model=!su.model;renderSummary();scheduleInk();});
 $('summary-draft').oninput=()=>{prep.summaryDraft=$('summary-draft').value;save();countDraft();};countDraft();
}
function countDraft(){const n=words($('summary-draft').value);$('word-count').textContent=n+' / 60 词'+(n>60?' · 已超出 '+(n-60)+' 词，请压缩':'');$('word-count').classList.toggle('overlimit',n>60);}
function renderTranslationPaper(){const item=tr(),step=state.trSteps[item.id]||0;const shown=Math.max(0,step-2);
 $('title').textContent='Build the sentence';$('subtitle').textContent='先建立主干，再把意思连接起来。';$('sectionletter').textContent=item.id;$('articlelabel').textContent='TRANSLATION';$('sourcehint').textContent='翻译：使用指定词，忠实表达中文逻辑';$('readingprogress').textContent=`第 ${D.translations.indexOf(item)+1} 题 / ${D.translations.length} · ${step===0?'读题':step===1?'划分意群':step===2?'句型提示':'已展开 '+Math.min(shown,item.chunks.length)+' / '+item.chunks.length+' 个英文意群'}`;
 $('papercontrols').innerHTML=`<span>指定词</span><strong>${esc(item.word)}</strong><span>中文 → 结构 → 英文</span>`;
 $('paper-content').innerHTML=`<p class="cn-stem">${esc(item.cn)}</p>${step>=1?`<div class="chunks">${item.chunks.map((c,i)=>`<div class="chunk"><span class="cn">${i+1}. ${esc(c[0])}</span>${shown>i?`<span class="en" lang="en">${esc(c[1])}</span>`:'<span class="empty-en">英文意群待揭示</span>'}</div>`).join('')}</div>`:'<p class="hint">先读题，确定句子主干与逻辑；点击右侧“下一步”开始拆解。</p>'}${state.trFull[item.id]?`<div class="sample"><div class="step-label">试卷参考答案 · 原文照录</div><p class="tr-official" lang="en">${esc(item.chunks.map(c=>c[1]).join('\n'))}</p></div>`:''}`;
}
function renderTranslation(){const item=tr(),step=state.trSteps[item.id]||0,max=item.chunks.length+2;
 $('panel-content').innerHTML=`<div class="step-label">TRANSLATION / 第 52—55 题</div><div class="questionnav">${D.translations.map(x=>`<button data-tr="${x.id}" class="${x.id===item.id?'active':''}">${x.id} · ${x.word}</button>`).join('')}</div><h2>把长句，一步步搭起来。</h2><p class="hint">${step===0?'下一步：先划分中文意群。':step===1?'下一步：揭示句型提示。':step<max?'下一步：揭示下一个英文意群。':'本题英文意群已全部展开。'}</p><div class="actions"><button id="tr-prev" ${step===0?'disabled':''}>← 上一步</button><button id="tr-next" class="primary" ${step===max?'disabled':''}>下一步 →</button></div><div class="row"><button id="tr-answer">${state.trFull[item.id]?'收起完整答案':'显示完整答案'}</button><button id="tr-restart">重新讲解</button></div>${step>=2?`<div class="teaching-note"><h4>句型提示</h4><p>${esc(item.structure)}</p></div><details><summary>本题易错点</summary><p>${esc(item.pitfall)}</p></details><details><summary>可接受表达／课堂改写</summary><p class="english">${esc(item.alternative)}</p></details>`:''}<details id="notes-details"><summary>教师备注 · 自动保存</summary><label class="fieldlabel" for="teacher-note">第 ${item.id} 题的补充表达与课堂提醒</label><textarea id="teacher-note" placeholder="课前写下自己的提醒…">${esc(prep.notes[item.id]||'')}</textarea></details><p class="hint">备注随“导出已备课 HTML”保存；重新讲解不清空备注。</p>`;
 document.querySelectorAll('[data-tr]').forEach(b=>b.onclick=()=>{state.current.T=+b.dataset.tr;render();});on('tr-prev',()=>{state.trSteps[item.id]=step-1;render();});on('tr-next',()=>{state.trSteps[item.id]=step+1;render();});on('tr-answer',()=>{state.trFull[item.id]=!state.trFull[item.id];render();});on('tr-restart',()=>{state.trSteps[item.id]=0;state.trFull[item.id]=false;render();});$('teacher-note').oninput=()=>{prep.notes[item.id]=$('teacher-note').value;save();};
}
let previousPanel=null;
function render(){document.body.classList.toggle('translation-mode',state.section==='T');renderPaper();if(state.section==='U')renderSummary();else if(state.section==='T')renderTranslation();else renderReading();
 const panelKey=state.section+'|'+(state.current[state.section]??'');
 if(previousPanel!==panelKey){$('question-scroll').scrollTop=0;previousPanel=panelKey}
 scheduleInk();
}
function openSection(id){if(!['A','B','C','S','U','T'].includes(id))return;state.section=id;state.outline=false;selection=null;$('match-status').textContent='';document.querySelectorAll('[data-section]').forEach(b=>{b.classList.toggle('active',b.dataset.section===id);b.setAttribute('aria-pressed',b.dataset.section===id);});setInkTool('browse');renderPrep();render();}
function openQuestion(id){const s=D.sections.find(s=>s.questions.some(x=>x.id===id));if(!s)return;state.current[s.id]=id;if(state.section!==s.id)openSection(s.id);else{setInkTool('browse');render();}}
document.querySelectorAll('[data-section]').forEach(b=>b.onclick=()=>openSection(b.dataset.section));
on('phrase-add',addBatch);on('phrase-selection',addSelection);on('phrase-toggle',()=>{state.showPhrases=!state.showPhrases;renderPrep();renderPaper();});on('phrase-undo',()=>{const prev=prepUndo[state.section]?.pop();if(prev){prep.phrases[state.section]=prev;save();renderPrep();renderPaper();$('match-status').textContent='已撤销最近一次词组操作。';}});
$('phrase-input').oninput=()=>{prep.drafts[state.section]=$('phrase-input').value;save();};
on('font',()=>{document.body.classList.toggle('large');const large=document.body.classList.contains('large');$('font').textContent=large?'恢复字号':'大字投屏';$('font').setAttribute('aria-pressed',large);scheduleInk();});
on('fullscreen',async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{$('save-status').textContent='请使用浏览器菜单进入全屏。';}});
document.addEventListener('fullscreenchange',()=>{$('fullscreen').textContent=document.fullscreenElement?'退出全屏':'全屏';});
on('reset',()=>{const b=$('reset');if(b.dataset.armed!=='yes'){b.dataset.armed='yes';b.textContent='再点一次确认重置';setTimeout(()=>{b.dataset.armed='';b.textContent='重置课堂';},5000);return;}b.dataset.armed='';b.textContent='重置课堂';state=fresh();previousPanel=null;openSection('A');});
on('export',()=>{save();const doc=new DOMParser().parseFromString(BASE,'text/html'),packed=copy(prep);packed.bundle='export-'+Date.now()+'-'+Math.random().toString(36).slice(2);doc.getElementById('prep-seed').textContent=JSON.stringify(packed).replace(/</g,'\\u003c');const blob=new Blob(['<!DOCTYPE html>\n'+doc.documentElement.outerHTML],{type:'text/html;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='2026课堂示例_已备课互动课堂.html';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);$('save-status').textContent='已发起下载：备课内容已打包，打开导出文件时答案与课堂进度从初始状态开始。';});
document.addEventListener('keydown',e=>{if(e.altKey||e.ctrlKey||e.metaKey||/INPUT|TEXTAREA|SELECT|BUTTON/.test(document.activeElement.tagName))return;if(e.key==='ArrowRight'||e.key==='ArrowLeft'){const delta=e.key==='ArrowRight'?1:-1;if(q()){e.preventDefault();openQuestion(q().id+delta);}else if(state.section==='T'){const n=state.current.T+delta;if(n>=52&&n<=55){e.preventDefault();state.current.T=n;render();}}}});

let scheduleInk,setInkTool;
// Transient, layout-isolated annotation. Committed and live strokes use separate canvases.
(()=>{
 function hashText(s){let h=2166136261;for(let i=0;i<s.length;i++)h=Math.imul(h^s.charCodeAt(i),16777619);return (h>>>0).toString(36)}
 const layers=new Map(), histories=new Map(), surfaces=[];
 let mode='browse',active=null,syncQueued=false,liveQueued=false;
 const clone=x=>JSON.parse(JSON.stringify(x));
 const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
 const lines=s=>layers.get(s.key)||[];
 function status(message){$('ink-status').textContent=message}
 function setTool(tool){
  if(!['browse','pen','highlight','eraser'].includes(tool))return;
  cancel();mode=tool;
  document.querySelectorAll('[data-tool]').forEach(b=>{b.classList.toggle('active',b.dataset.tool===tool);b.setAttribute('aria-pressed',b.dataset.tool===tool)});
  surfaces.forEach(s=>{s.live.classList.toggle('enabled',tool!=='browse');s.live.classList.toggle('eraser',tool==='eraser')});
  status(({browse:'浏览模式：可滚动、选字和点题。',pen:'画笔模式：可在原文及讲解区流畅书写；滚动时切回浏览。',highlight:'高光模式：半透明标注重点句，不遮文字。',eraser:'橡皮模式：碰到笔迹即可擦除整笔；支持手写笔橡皮端。'})[tool]);
 }
 function smooth(points){
  if(points.length<3)return points;
  return points.map((p,i)=>i===0||i===points.length-1?p:[
   (points[i-1][0]+3*p[0]+points[i+1][0])/5,
   (points[i-1][1]+3*p[1]+points[i+1][1])/5,
   (points[i-1][2]+3*p[2]+points[i+1][2])/5
  ]);
 }
 function widthAt(line,p){return line.width*(line.tool==='pen'&&line.pointerType==='pen'?0.74+0.52*p[2]:1)}
 function paintStroke(c,line,s){
  const points=smooth(line.points).map(p=>[p[0]*s.w,p[1]*s.h,p[2]]);
  if(!points.length)return;
  c.save();c.globalAlpha=line.tool==='highlight'?.24:1;c.strokeStyle=line.color;c.fillStyle=line.color;c.lineCap='round';c.lineJoin='round';
  if(points.length===1){c.beginPath();c.arc(points[0][0],points[0][1],widthAt(line,points[0])/2,0,Math.PI*2);c.fill();c.restore();return}
  if(line.tool==='highlight'){
   c.lineWidth=line.width;c.beginPath();c.moveTo(points[0][0],points[0][1]);
   if(points.length===2)c.lineTo(points[1][0],points[1][1]);
   else{for(let i=1;i<points.length;i++){const a=points[i-1],b=points[i];c.quadraticCurveTo(a[0],a[1],(a[0]+b[0])/2,(a[1]+b[1])/2)}const last=points.at(-1);c.lineTo(last[0],last[1])}
   c.stroke();c.restore();return;
  }
  if(points.length===2){c.lineWidth=(widthAt(line,points[0])+widthAt(line,points[1]))/2;c.beginPath();c.moveTo(points[0][0],points[0][1]);c.lineTo(points[1][0],points[1][1]);c.stroke();c.restore();return}
  for(let i=1;i<points.length;i++){
   const a=points[i-1],b=points[i],start=i===1?a:[(points[i-2][0]+a[0])/2,(points[i-2][1]+a[1])/2],end=[(a[0]+b[0])/2,(a[1]+b[1])/2];
   c.lineWidth=(widthAt(line,a)+widthAt(line,b))/2;
   c.beginPath();c.moveTo(start[0],start[1]);c.quadraticCurveTo(a[0],a[1],end[0],end[1]);c.stroke();
  }
  const a=points.at(-2),b=points.at(-1);
  c.lineWidth=widthAt(line,b);c.beginPath();c.moveTo((a[0]+b[0])/2,(a[1]+b[1])/2);c.lineTo(b[0],b[1]);c.stroke();c.restore();
 }
 function clearCanvas(c,s){c.setTransform(s.dpr,0,0,s.dpr,0,0);c.clearRect(0,0,s.w,s.h)}
 function drawBase(s){if(!s.baseCtx)return;clearCanvas(s.baseCtx,s);for(const line of lines(s))paintStroke(s.baseCtx,line,s)}
 function drawLive(s){if(!s.liveCtx)return;clearCanvas(s.liveCtx,s);if(active?.surface===s&&active.stroke)paintStroke(s.liveCtx,active.stroke,s)}
 function queueLive(){if(liveQueued)return;liveQueued=true;requestAnimationFrame(()=>{liveQueued=false;for(const s of surfaces)drawLive(s)})}
 function keyFor(s,w,h){const id=s.kind==='panel'||state.section==='T'?String(state.current[state.section]||'51'):state.section;const body=s.host.firstElementChild?.textContent||'';return `${state.section}|${s.kind}|${id}|${w}x${h}|${hashText(body)}|${document.body.classList.contains('large')?'large':'normal'}`}
 function sync(){syncQueued=false;for(const s of surfaces){
  const w=Math.max(1,Math.round(s.host.clientWidth)),h=Math.max(1,Math.round(s.host.clientHeight)),key=keyFor(s,w,h);
  if(active?.surface===s&&key!==s.key)cancel();
  s.key=key;s.w=w;s.h=h;s.dpr=Math.min(devicePixelRatio||1,2);
  for(const canvas of [s.base,s.live]){canvas.style.width=w+'px';canvas.style.height=h+'px';const cw=Math.ceil(w*s.dpr),ch=Math.ceil(h*s.dpr);if(canvas.width!==cw||canvas.height!==ch){canvas.width=cw;canvas.height=ch}}
  s.baseCtx=s.base.getContext('2d');s.liveCtx=s.live.getContext('2d');drawBase(s);drawLive(s);
 }}
 function schedule(){if(syncQueued)return;syncQueued=true;requestAnimationFrame(sync)}
 function point(s,e,lastPressure=.5){const r=s.live.getBoundingClientRect();const pressure=e.pointerType==='pen'&&e.pressure>0?clamp(e.pressure,0.05,1):lastPressure;return [clamp((e.clientX-r.left)/s.w,0,1),clamp((e.clientY-r.top)/s.h,0,1),pressure]}
 function appendPoint(a,p){const pts=a.stroke.points,last=pts.at(-1),dx=(p[0]-last[0])*a.surface.w,dy=(p[1]-last[1])*a.surface.h,d=Math.hypot(dx,dy);if(d<.45&&Math.abs(p[2]-last[2])<.07)return;
  const steps=Math.max(1,Math.ceil(d/8));for(let i=1;i<=steps;i++){const f=i/steps;pts.push([last[0]+(p[0]-last[0])*f,last[1]+(p[1]-last[1])*f,last[2]+(p[2]-last[2])*f])}
 }
 function ptSeg(p,a,b){const dx=b[0]-a[0],dy=b[1]-a[1],d=dx*dx+dy*dy,t=d?clamp(((p[0]-a[0])*dx+(p[1]-a[1])*dy)/d,0,1):0;return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)}
 function cross(a,b,c){return(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])}
 function segDist(a,b,c,d){if(cross(a,b,c)*cross(a,b,d)<0&&cross(c,d,a)*cross(c,d,b)<0)return 0;return Math.min(ptSeg(a,c,d),ptSeg(b,c,d),ptSeg(c,a,b),ptSeg(d,a,b))}
 function erase(s,from,to){const pix=p=>[p[0]*s.w,p[1]*s.h],a=pix(from),b=pix(to);layers.set(s.key,lines(s).filter(line=>{const pts=line.points.map(pix),radius=16+line.width/2;if(pts.length===1)return ptSeg(pts[0],a,b)>radius;return !pts.slice(1).some((p,i)=>segDist(a,b,pts[i],p)<=radius)}));drawBase(s)}
 function saveHistory(a){const after=layers.get(a.key)||[];if(JSON.stringify(after)!==JSON.stringify(a.before)){const hist=histories.get(a.section)||[];hist.push([{key:a.key,before:a.before}]);histories.set(a.section,hist)}}
 function cancel(e){if(e?.pointerId!==undefined&&active&&e.pointerId!==active.id)return;if(!active)return;const a=active;if(a.stroke)layers.set(a.key,a.before);else saveHistory(a);active=null;if(a.surface.live.hasPointerCapture?.(a.id))a.surface.live.releasePointerCapture(a.id);drawBase(a.surface);drawLive(a.surface)}
 function finish(e){if(!active||e.pointerId!==active.id)return;const a=active,s=a.surface,p=point(s,e,a.last[2]);if(a.stroke){appendPoint(a,p);layers.set(a.key,[...lines(s),a.stroke])}else erase(s,a.last,p);
  saveHistory(a);
  active=null;if(s.live.hasPointerCapture?.(e.pointerId))s.live.releasePointerCapture(e.pointerId);drawBase(s);drawLive(s);
 }
 for(const host of document.querySelectorAll('.ink-host')){
  const base=document.createElement('canvas'),live=document.createElement('canvas');base.className='ink-canvas ink-committed';live.className='ink-canvas ink-live';base.setAttribute('aria-hidden','true');live.setAttribute('aria-label','触屏手写批注区域');host.append(base,live);
  const s={host,base,live,kind:host.dataset.surface,key:'',w:1,h:1,dpr:1};surfaces.push(s);
  live.addEventListener('pointerdown',e=>{const eraserTip=e.pointerType==='pen'&&e.button===5,erasing=mode==='eraser'||eraserTip;if(mode==='browse'||active||e.isPrimary===false||(e.button!==0&&!(e.pointerType==='pen'&&erasing)))return;e.preventDefault();sync();const p=point(s,e);active={id:e.pointerId,section:state.section,surface:s,key:s.key,before:clone(lines(s)),last:p,stroke:erasing?null:{tool:mode,color:mode==='highlight'?'#e5b920':$('ink-color').value,width:mode==='highlight'?23:Number($('ink-size').value),pointerType:e.pointerType||'touch',points:[p]}};live.setPointerCapture(e.pointerId);if(erasing)erase(s,p,p);else drawLive(s)});
  live.addEventListener('pointermove',e=>{if(active?.id!==e.pointerId)return;e.preventDefault();const samples=e.getCoalescedEvents?.();for(const sample of samples?.length?samples:[e]){const p=point(s,sample,active.last[2]);if(active.stroke)appendPoint(active,p);else erase(s,active.last,p);active.last=p}if(active.stroke)queueLive()});
  live.addEventListener('pointerup',finish);live.addEventListener('pointercancel',cancel);live.addEventListener('lostpointercapture',()=>{if(active?.surface===s)cancel()});
  new ResizeObserver(schedule).observe(host);new MutationObserver(schedule).observe(host,{childList:true,subtree:true});
 }
 document.querySelectorAll('[data-tool]').forEach(b=>b.onclick=()=>setTool(b.dataset.tool));
 $('ink-undo').onclick=()=>{cancel();const stack=histories.get(state.section)||[],change=stack.pop();if(!change){status('本篇还没有可以撤销的批注。');return}for(const item of change)layers.set(item.key,item.before);sync();status('已撤销本篇最近一次笔迹操作。')};
 $('ink-clear').onclick=()=>{cancel();if(!confirm('清空当前板块所有版面上的批注？可用“撤销笔迹”恢复。'))return;const changes=[],prefix=state.section==='T'?'T|'+state.current.T+'|':state.section+'|';for(const[key,strokes]of layers){if(key.startsWith(prefix)&&strokes.length){changes.push({key,before:clone(strokes)});layers.set(key,[])}}if(changes.length){const hist=histories.get(state.section)||[];hist.push(changes);histories.set(state.section,hist)}sync();status('本篇批注已清空；需要恢复时点“撤销笔迹”。')};
 window.addEventListener('resize',schedule);$('font').addEventListener('click',schedule);document.querySelectorAll('[data-section]').forEach(b=>b.addEventListener('click',()=>{cancel();setTool('browse');schedule()}));document.addEventListener('keydown',e=>{if(e.key==='Escape')setTool('browse')});
 scheduleInk=schedule;setInkTool=setTool;setTool('browse');sync();
 window.annotationDebug={setTool,counts:()=>Array.from(layers.values()).reduce((n,x)=>n+x.length,0),strokes:()=>Array.from(layers.entries()).filter(([key])=>key.startsWith(state.section+'|')).flatMap(([,v])=>clone(v)),geometry:{ptSeg,segDist}};
})();
openSection('A');if(!storageOK)$('save-status').textContent='当前浏览器无法自动保存；请使用导出已备课 HTML。';

// Size the column against its actual top, including the introductory rows before they scroll away.
function enableQuestionScroll(){
 const dock=document.querySelector('.q-dock'), pane=document.getElementById('question-scroll');
 const track=document.getElementById('q-track'), thumb=track?.firstElementChild;
 const up=document.getElementById('q-up'), down=document.getElementById('q-down');
 const tools=document.querySelector('.ink-toolbar');
 if(!dock||!pane||!track||!up||!down||!window.ResizeObserver)return;
 const desktop=window.matchMedia('(min-width:901px)');
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
 let extent=0,travel=0,drag=null,pending=false;
 function update(){
  pending=false;
  if(!desktop.matches){dock.style.removeProperty('--room');return}
  const offset=tools?Math.ceil(tools.getBoundingClientRect().height):0;
  if(dock.style.getPropertyValue('--controls-height')!==offset+'px')dock.style.setProperty('--controls-height',offset+'px');
  const rect=dock.getBoundingClientRect(),view=window.innerHeight;
  const available=Math.max(165,Math.floor(view-rect.top-12));
  if(Math.abs(rect.height-available)>=1)dock.style.setProperty('--room',available+'px');
  const h=track.clientHeight,y=pane.scrollTop;
  extent=Math.max(0,pane.scrollHeight-pane.clientHeight);
  const len=clamp(Math.round(h*pane.clientHeight/Math.max(1,pane.scrollHeight)),Math.min(44,h),h);
  travel=h-len;
  const f=extent?clamp(y/extent,0,1):0;
  thumb.style.height=len+'px';
  thumb.style.transform='translateY('+Math.round(travel*f)+'px)';
  up.disabled=y<1;down.disabled=extent-y<1;
  track.setAttribute('aria-disabled',String(!extent));
  track.setAttribute('aria-valuenow',Math.round(f*100));
 }
 function schedule(){if(!pending){pending=true;requestAnimationFrame(update)}}
 function move(px){pane.scrollTop+=px;update()}
 function step(){return Math.max(60,Math.round((pane.clientHeight-60)*.7))}
 up.addEventListener('click',()=>move(-step()));
 down.addEventListener('click',()=>move(step()));
 track.addEventListener('pointerdown',e=>{
  if(e.button!==0||drag||!extent)return;
  e.preventDefault();
  const box=thumb.getBoundingClientRect();
  if(e.clientY<box.top||e.clientY>box.bottom){move(e.clientY<box.top?-step():step());return}
  drag={id:e.pointerId,offset:e.clientY-box.top};
  track.setPointerCapture(e.pointerId);track.classList.add('dragging')
 });
 track.addEventListener('pointermove',e=>{
  if(!drag||drag.id!==e.pointerId||!travel)return;
  pane.scrollTop=extent*clamp((e.clientY-track.getBoundingClientRect().top-drag.offset)/travel,0,1);
  schedule();
 });
 for(const ev of ['pointerup','pointercancel','lostpointercapture'])track.addEventListener(ev,e=>{
  if(drag&&drag.id===e.pointerId){drag=null;track.classList.remove('dragging');schedule()}
 });
 dock.addEventListener('keydown',e=>{
  if(!desktop.matches||e.target.closest('input,textarea,select,[contenteditable]')||e.altKey||e.ctrlKey||e.metaKey)return;
  const deltas={ArrowUp:-48,ArrowDown:48,PageDown:step(),PageUp:-step(),Home:-extent,End:extent};
  if(Object.hasOwnProperty.call(deltas,e.key)){e.preventDefault();move(deltas[e.key])}
 });
 dock.querySelector('.q-rail').addEventListener('wheel',e=>{
  if(!e.ctrlKey&&e.deltaY){e.preventDefault();move(e.deltaY*(e.deltaMode===1?20:e.deltaMode===2?step():1))}
 },{passive:false});
 pane.addEventListener('scroll',schedule,{passive:true});
 window.addEventListener('scroll',schedule,{passive:true});
 window.addEventListener('resize',schedule);
 const observer=new ResizeObserver(schedule);
 [pane,pane.firstElementChild,track,tools,document.querySelector('#sections'),document.querySelector('#prep'),document.querySelector('.opening'),document.querySelector('.savebar'),document.querySelector('header'),document.querySelector('.ink-help'),document.querySelector('.readingbar')].forEach(el=>{if(el)observer.observe(el)});
 dock.classList.add('rail-ready');
 update();
}
enableQuestionScroll();

