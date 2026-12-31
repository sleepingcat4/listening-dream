'use strict';
const $=s=>document.querySelector(s),params=new URLSearchParams(location.search),audio=$('#audio');
const state={source:['lyria','ai-cover','mureka'].includes(params.get('source'))?params.get('source'):'all',q:params.get('q')||'',vocals:['all','yes','no','unknown'].includes(params.get('vocals'))?params.get('vocals'):'all',length:['all','short','medium','long','unknown'].includes(params.get('length'))?params.get('length'):'all',sort:['relevance','recent','popular'].includes(params.get('sort'))?params.get('sort'):'relevance',page:0,busy:false,items:[],request:0};
let timer,suggestionTimer,controller,stats,current,detailItem,lastFocus,suggestionController,playAttempt=0;
const number=n=>new Intl.NumberFormat().format(n),duration=n=>n?Math.floor(Math.round(n)/60)+':'+String(Math.round(n)%60).padStart(2,'0'):'Duration unavailable';
function el(tag,cls,text){const node=document.createElement(tag);if(cls)node.className=cls;if(text!==undefined)node.textContent=text;return node;}
function sync(){
 $('#query').value=state.q;$('#clear-query').hidden=!state.q;for(const key of ['source','vocals','length','sort'])$('#'+key).value=state[key];
 document.querySelectorAll('[data-query]').forEach(b=>b.classList.toggle('active',b.dataset.query===state.q));
 const p=new URLSearchParams();for(const key of ['q','source','vocals','length','sort'])if(state[key]&&state[key]!==({source:'all',vocals:'all',length:'all',sort:'relevance'}[key]||''))p.set(key,state[key]);history.replaceState(null,'',location.pathname+(p.size?'?'+p:''));
}
function paintPlaying(){document.querySelectorAll('[data-track]').forEach(card=>{const on=card.dataset.track===current?.id;card.classList.toggle('playing',on);const b=card.querySelector('.play');if(!b)return;b.textContent=on&&!audio.paused?'Ⅱ':'▶';b.setAttribute('aria-label',(on&&!audio.paused?'Pause ':'Play ')+card.dataset.title);});}
async function play(item){
 if(!item||!item.playable)return;const attempt=++playAttempt;
 if(current?.id===item.id&&!audio.paused){audio.pause();return;}
 $('#player').hidden=false;$('#player-status').textContent='Loading audio…';
 if(current?.id!==item.id){current=item;audio.src=item.media_url;$('#player-title').textContent=item.title;$('#player-prompt').textContent=item.prompt||'No sound prompt in the source metadata.';}
 try{await audio.play();if(attempt===playAttempt)$('#player-status').textContent='In-app listening · Listening Dream';}catch{if(attempt===playAttempt)$('#player-status').textContent='Playback unavailable. Try the play control or another track.';}
 paintPlaying();
}
function step(offset){const playable=state.items.filter(x=>x.playable),index=playable.findIndex(x=>x.id===current?.id),next=index+offset;if(next>=0&&next<playable.length)play(playable[next]);}
function murekaLink(item,style){
 const link=el('a',style,'Open '+item.external_url.split('.').pop().toUpperCase()+' ↗');
 link.href=item.external_url;link.target='_blank';link.rel='noopener noreferrer';
 link.setAttribute('aria-label',link.textContent+' '+item.title+' on Mureka (new tab)');
 return link;
}
function details(item,button){
 $('#detail .external-link')?.remove();
 if(item.external_url)$('#detail-note').after(murekaLink(item,'details external-link'));
 detailItem=item;$('#detail-play').hidden=!item.playable;lastFocus=button;$('#detail-title').textContent=item.title;$('#detail-prompt').textContent=item.prompt||'No sound prompt was included in the source metadata.';const facts=[duration(item.duration),number(item.favorites)+' favorites'];if(item.published){const d=new Date(item.published);if(!Number.isNaN(d.valueOf()))facts.push(d.toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}));}$('#detail-facts').textContent=facts.join(' · ');$('#detail-note').textContent=(item.vocals===null?'Vocals not labelled.':item.vocals?'Source reports vocals.':'Source reports no vocals.')+(item.has_lyrics?' Lyrics metadata is available and searchable.':' Lyrics metadata is unavailable.')+(item.playable?' Labels are not independently verified.':item.external_url?' Audio opens on Mureka in a new tab.':' Audio not found.');$('#detail').showModal();}
function closeDetails(){if($('#detail').open)$('#detail').close();lastFocus?.focus();}
function card(item){
 const article=el('article','track tone-'+(parseInt(item.id.slice(0,2),16)%4));article.dataset.track=item.id;article.dataset.title=item.title;
 const art=el('div','art'),wave=el('span','wave');wave.setAttribute('aria-hidden','true');for(let i=0;i<17;i++)wave.append(el('i'));const button=el('button','play','▶');button.setAttribute('aria-label','Play '+item.title);button.addEventListener('click',()=>play(item));art.append(wave);if(item.playable)art.append(button);else if(item.external_url)art.append(murekaLink(item,'metadata-badge'));else art.append(el('span','metadata-badge','Audio not found'));art.append(el('span','duration',duration(item.duration)));
 const info=el('div','track-info'),title=el('button','track-title',item.title);title.addEventListener('click',()=>details(item,title));info.append(title,el('p','prompt',item.prompt||'A sound waiting to be discovered. No prompt available.'));
 const foot=el('div','track-foot');foot.append(el('span','source-badge',({'lyria':'Lyria','ai-cover':'AI-Cover','mureka':'Mureka'}[item.source]||'Music')+' · '+number(item.favorites)+' favorites'));const detail=el('button','details','Track details ↗');detail.addEventListener('click',()=>details(item,detail));foot.append(detail);info.append(foot);article.append(art,info);return article;
}
async function load(reset=true){
 if(!reset&&state.busy)return;if(reset){state.page=0;controller?.abort();}
 const request=++state.request;controller=new AbortController();state.busy=true;$('#results').setAttribute('aria-busy','true');$('#loading').hidden=false;$('#more').hidden=true;$('#empty').hidden=true;$('#error').hidden=true;sync();
 try{
  const p=new URLSearchParams({q:state.q,source:state.source,vocals:state.vocals,length:state.length,sort:state.sort,page:String(state.page),size:'24'});const r=await fetch('/api/search?'+p,{signal:controller.signal});if(!r.ok)throw new Error();const data=await r.json();if(request!==state.request)return;
  if(reset){state.items=[];$('#results').replaceChildren();}state.items.push(...data.items);const fragment=document.createDocumentFragment();data.items.forEach(item=>fragment.append(card(item)));$('#results').append(fragment);paintPlaying();
  $('#results-heading').textContent=state.q?'Sounds for “'+state.q+'”.':'Let your ears wander.';$('#count').textContent=(data.limited?'Top matches · ':number(data.total)+' tracks · ')+(stats?number(stats.total)+' in the collection':'All collections');$('#empty').hidden=!(reset&&data.items.length===0);$('#more').hidden=!data.has_more;
 }catch(error){if(error.name!=='AbortError'&&request===state.request)$('#error').hidden=false;}finally{if(request===state.request){state.busy=false;$('#loading').hidden=true;$('#results').setAttribute('aria-busy','false');}}
}
async function suggest(){const value=$('#query').value.trim();if(value.length<2){$('#suggestions').replaceChildren();return;}suggestionController?.abort();suggestionController=new AbortController();try{const r=await fetch('/api/suggest?'+new URLSearchParams({q:value}),{signal:suggestionController.signal});if(!r.ok)return;const data=await r.json();if($('#query').value.trim()!==value)return;const prefix=value.replace(/[^\s]*$/,'');$('#suggestions').replaceChildren(...data.suggestions.map(word=>{const option=el('option');option.value=prefix+word;return option;}));}catch{}}
function searchNow(){clearTimeout(timer);clearTimeout(suggestionTimer);state.q=$('#query').value.trim();load();}
$('#search-form').addEventListener('submit',e=>{e.preventDefault();if(matchMedia('(max-width:640px)').matches)$('#query').blur();searchNow();});
$('#query').addEventListener('input',e=>{$('#clear-query').hidden=!$('#query').value;clearTimeout(timer);clearTimeout(suggestionTimer);if(e.isComposing)return;suggestionTimer=setTimeout(suggest,300);timer=setTimeout(searchNow,650);});
$('#clear-query').addEventListener('click',()=>{$('#query').value='';$('#suggestions').replaceChildren();searchNow();$('#query').focus();});
for(const key of ['source','vocals','length','sort'])$('#'+key).addEventListener('change',()=>{state[key]=$('#'+key).value;searchNow();});
$('#topics').addEventListener('click',e=>{const b=e.target.closest('[data-query]');if(!b)return;$('#query').value=b.dataset.query;searchNow();});
$('#more').addEventListener('click',()=>{state.page++;load(false);});$('#retry').addEventListener('click',()=>load(state.page===0));$('#reset').addEventListener('click',()=>{Object.assign(state,{q:'',source:'all',vocals:'all',length:'all',sort:'relevance'});load();});
$('#previous').addEventListener('click',()=>step(-1));$('#next').addEventListener('click',()=>step(1));$('#close-player').addEventListener('click',()=>{playAttempt++;audio.pause();audio.removeAttribute('src');audio.load();current=null;$('#player').hidden=true;paintPlaying();});
audio.addEventListener('play',paintPlaying);audio.addEventListener('pause',paintPlaying);audio.addEventListener('ended',paintPlaying);audio.addEventListener('error',()=>{if(current)$('#player-status').textContent='This audio could not be loaded. Please try another track.';});audio.addEventListener('contextmenu',e=>e.preventDefault());
$('#close-detail').addEventListener('click',closeDetails);$('#detail').addEventListener('cancel',e=>{e.preventDefault();closeDetails();});$('#detail').addEventListener('click',e=>{if(e.target===$('#detail'))closeDetails();});$('#detail-play').addEventListener('click',()=>{closeDetails();play(detailItem);});
(async()=>{try{const r=await fetch('/api/stats');if(r.ok)stats=await r.json();}catch{}load();})();
