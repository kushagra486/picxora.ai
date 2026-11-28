const TOKEN=document.querySelector('meta[name=studio-token]').content;
const $=s=>document.querySelector(s);
let S=null,tab='Today',open_={},videoName='',csvPath='',recorder=null,seen={},booted=false;
function h(tag,attrs={},...kids){const e=document.createElement(tag);for(const[k,v]of Object.entries(attrs)){if(k.startsWith('on'))e[k]=v;else if(k==='class')e.className=v;else if(v!==false&&v!=null)e.setAttribute(k,v===true?'':v)}kids.flat(Infinity).forEach(c=>c!=null&&e.append(c));return e}
async function api(url,body,raw){const o=body===undefined?{}:{method:'POST',headers:{'X-Studio-Token':TOKEN},body:raw?body:JSON.stringify(body)};
  let r;try{r=await fetch(url,o)}catch{throw Error('The studio server is not running. Start it with start.bat.')}
  const d=await r.json();if(!r.ok)throw Error(d.error||r.status);return d}
const guard=fn=>async(...a)=>{try{await fn(...a)}catch(e){alert(e.message)}};

/* Safe markdown: everything becomes text nodes; only http(s) links are clickable. */
function inline(el,t){const re=/\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s)|]+)/g;let i=0,m;
  while((m=re.exec(t))){el.append(t.slice(i,m.index));
    if(m[1])el.append(h('b',{},m[1]));else if(m[2])el.append(h('code',{},m[2]));else el.append(h('a',{href:m[4]||m[5],target:'_blank',rel:'noopener noreferrer'},m[3]||m[5]));i=re.lastIndex}
  el.append(t.slice(i));return el}
function markdown(src){const box=h('div',{class:'doc'});let list=null,table=null,code=null;
  for(const line of src.split(/\r?\n/)){
    if(line.startsWith('```')){if(code){code=null}else{code=h('pre');box.append(code)}continue}
    if(code){code.append(line+'\n');continue}
    if(/^\s*\|.*\|\s*$/.test(line)){list=null;if(/^[\s|:-]+$/.test(line))continue;const cells=line.trim().slice(1,-1).split('|');const first=!table;if(first){table=h('table');box.append(table)}table.append(h('tr',{},cells.map(c=>inline(h(first?'th':'td'),c.trim()))));continue}
    table=null;let m;
    if((m=line.match(/^(#{1,6})\s+(.*)/))){list=null;box.append(inline(h('h'+Math.min(5,m[1].length+2)),m[2]))}
    else if((m=line.match(/^\s*(?:[-*]|\d+\.)\s+(.*)/))){if(!list){list=h('ul');box.append(list)}list.append(inline(h('li'),m[1]))}
    else{list=null;if(line.trim())box.append(inline(h('p'),line))}}
  return box}

const card=(title,...kids)=>h('div',{class:'card'},title?h('h2',{},title):null,kids);
const field=(label,el)=>h('div',{},h('label',{},label,el));
const input=(id,ph='')=>h('input',{id,placeholder:ph});
const area=(id,ph='')=>h('textarea',{id,placeholder:ph});
const select=(id,opts)=>h('select',{id},opts.map(o=>h('option',{value:o[0]},o[1])));
const button=(text,fn,cls='')=>h('button',{class:'btn '+cls,onclick:guard(fn)},text);
async function task(body){await api('/api/task',body);await refresh()}
const formats=[['short','Short / Reel (9:16)'],['long','Long video (16:9)']];

function docs(key,files,empty){
  const wrap=h('div'),list=h('div',{class:'files'}),out=h('div');
  if(!files.length)return card('Saved',h('p',{class:'sub'},empty));
  if(!files.includes(open_[key]))open_[key]=files[0];
  const show=guard(async p=>{open_[key]=p;[...list.children].forEach(b=>b.classList.toggle('on',b.dataset.p===p));
    const {text}=await api('/api/file?path='+encodeURIComponent(p));if(open_[key]!==p)return;
    out.replaceChildren(button('Copy text',async()=>navigator.clipboard.writeText(text),'alt'),
      button('Make a video from this',async()=>{window.pending=p;go('Videos')},'alt'),markdown(text))});
  files.forEach(p=>list.append(h('button',{'data-p':p,onclick:()=>show(p)},p.split('/').pop().replace('.md',''))));
  wrap.append(card('Saved',list),h('div',{class:'card'},out));show(open_[key]);return wrap}

const views={
 Today(){const L=S.library,today=`daily/${S.today}.md`;
  return[head('Today','Five reel ideas for the day, with sources for anything timely.'),
   card(L.daily.includes(today)?"Today's ideas are ready":"Get today's ideas",field('Extra direction (optional)',input('t','e.g. exam week, tech news')),button(L.daily.includes(today)?'Generate again':"Generate today's ideas",()=>task({kind:'daily',text:$('#t').value}))),
   docs('daily',L.daily,'No ideas yet.')]},
 Niches(){return[head('Niche ideas','Compare content niches before you commit.'),card(null,field('About you and what you want',area('t','Your interests, time per week, goals')),button('Research niches',()=>task({kind:'niches',text:$('#t').value}))),docs('niches',S.library.niches,'No research yet.')]},
 'Content packs'(){return[head('Content packs','Hooks, script, shot plan, titles, captions and hashtags for one idea.'),card(null,field('Topic or idea',area('t')),field('Format',select('f',formats)),button('Create full pack',()=>task({kind:'pack',text:$('#t').value,format:$('#f').value}))),docs('packs',S.library.packs,'No packs yet.')]},
 Series(){const names=Object.keys(S.library.series);const files=names.flatMap(n=>S.library.series[n].map(f=>`series/${n}/${f}`));
  return[head('Episodic stories','A series bible keeps characters and plot consistent between episodes.'),
   card('New series',field('Series name',input('n')),field('Story idea',area('t')),button('Create series bible',()=>task({kind:'series',name:$('#n').value,text:$('#t').value}))),
   names.length?card('Next episode',field('Series',select('s',names.map(n=>[n,n]))),field('Notes (optional)',input('x')),button('Write next episode',()=>task({kind:'episode',series:$('#s').value,text:$('#x').value}))):null,
   docs('series',files,'No series yet.')]},
 Videos(){const L=S.library,sources=[...L.packs,...Object.entries(L.series).flatMap(([n,f])=>f.filter(x=>x!=='bible.md').map(x=>`series/${n}/${x}`)),...L.daily];
  const src=select('src',[['','No source file'],...sources.map(s=>[s,s])]);if(window.pending){if(!sources.includes(window.pending))src.append(h('option',{value:window.pending},window.pending));src.value=window.pending;window.pending=''}
  const editor=h('div',{id:'editor'}),list=h('div',{class:'files'},L.videos.map(v=>h('button',{class:v===videoName?'on':'',onclick:()=>{videoName=v;draw()}},v)));
  if(videoName)loadVideo(editor);
  return[head('Videos','Animated videos with your voice or a generated voice. 1) Create scenes  2) Add voice  3) Render.'),
   card('1. Create scenes',field('Topic (optional if you pick a source)',area('t')),field('Source script',src),h('div',{class:'row'},field('Format',select('f',formats)),field('Target length',input('len','e.g. 45 seconds or 8 minutes'))),button('Write scenes with Claude',()=>task({kind:'video',text:$('#t').value,source:$('#src').value,format:$('#f').value,length:$('#len').value}))),
   card('Your videos',L.videos.length?list:h('p',{class:'sub'},'No videos yet.')),editor]},
 Analytics(){const L=S.library;if(!L.csv.includes(csvPath))csvPath=L.csv[0]||'';
  const chart=h('div');if(csvPath)loadChart(chart);
  const keys=['Date','Platform','Title','Views','Likes','Comments','Shares','Saves','Followers gained'];
  return[head('YouTube and Instagram analysis','Works from files you export or numbers you type. It does not sign in to your accounts.'),
   card('Import a CSV export',h('p',{class:'sub'},'YouTube: Studio > Analytics > Advanced mode > export (unzip, use "Table data.csv"). Instagram: export content insights as CSV from Meta Business Suite.'),h('div',{class:'row'},field('Platform',select('pl',[['youtube','YouTube'],['instagram','Instagram']])),field('CSV file',h('input',{type:'file',accept:'.csv',onchange:guard(async e=>{const f=e.target.files[0];if(!f)return;await api(`/api/csv?platform=${$('#pl').value}&filename=${encodeURIComponent(f.name)}`,f,true);csvPath='';await refresh(true)})})))),
   card('Or add one post by hand',h('div',{class:'row'},keys.map((k,i)=>field(k,k==='Platform'?select('m'+i,[['YouTube','YouTube'],['Instagram','Instagram']]):h('input',{id:'m'+i,type:k==='Date'?'date':k==='Title'?'text':'number'})))),button('Save post',async()=>{await api('/api/manual',Object.fromEntries(keys.map((k,i)=>[k,$('#m'+i).value])));await refresh(true)})),
   L.csv.length?card('Your data',h('div',{class:'files'},L.csv.map(p=>h('button',{class:p===csvPath?'on':'',onclick:()=>{csvPath=p;draw()}},p.split('/').pop()))),chart):null,
   card('Claude analysis',field('Question (optional)',input('q','Which hooks worked best?')),button('Analyse my data',async()=>{if(!S.library.csv.length)throw Error('Import or add some data first');await task({kind:'analyze',text:$('#q').value})})),
   docs('reports',L.reports,'No reports yet.')]},
 Settings(){const p=S.profile;const make=(k,label)=>field(label,h('input',{id:'p_'+k,value:p[k]||''}));
  const keys=['channel_name','niche','language','audience','tone','voice','voice_speed'];
  const voice=select('p_voice',[['','Auto (Hindi female for Hindi/Hinglish, US female for English)'],...Object.entries(S.voices)]);voice.value=p.voice||'';
  const speed=h('input',{id:'p_voice_speed',type:'number',min:'0.6',max:'1.5',step:'0.05',value:p.voice_speed||'1.0'});
  return[head('Channel profile','Claude reads this before every task.'),card(null,make('channel_name','Channel name'),make('niche','Niche'),make('language','Language (Hinglish, Hindi or English)'),make('audience','Audience'),make('tone','Tone'),
   h('h2',{style:'margin-top:18px'},'Generated voice'),h('p',{class:'sub'},S.voice?'Kokoro voice is installed. It runs on this PC; the first use loads the model and is slower.':'Not installed. To use it, close the studio and double-click setup-voice.bat.'),
   h('div',{class:'row'},field('Voice',voice),field('Speed (1.0 = normal)',speed)),
   button('Save',async()=>{await api('/api/profile',Object.fromEntries(keys.map(k=>[k,$('#p_'+k).value])));await refresh();alert('Saved')}))]}
};
function head(t,s){return h('div',{},h('h1',{},t),h('p',{class:'sub'},s))}

async function loadVideo(box){const name=videoName;let v;try{v=await api('/api/video?name='+encodeURIComponent(name))}catch(e){box.append(card(null,e.message));return}
  if(name!==videoName)return;
  const upload=async(scene,blob,ext)=>{await api(`/api/audio?name=${name}&scene=${scene}&ext=${ext}`,blob,true);draw()};
  const picker=(scene)=>h('input',{type:'file',accept:'.webm,.wav,.mp3,.m4a,.ogg','aria-label':'Upload audio',onchange:guard(async e=>{const f=e.target.files[0];if(f)await upload(scene,f,'.'+f.name.split('.').pop().toLowerCase())})});
  const record=(n)=>{const b=button('Record',async()=>{
      if(recorder){if(recorder.button===b)recorder.media.stop();else throw Error('Stop the other recording first');return}
      const stream=await navigator.mediaDevices.getUserMedia({audio:true});const media=new MediaRecorder(stream,{mimeType:'audio/webm'}),parts=[];
      media.ondataavailable=e=>parts.push(e.data);media.onstop=guard(async()=>{stream.getTracks().forEach(t=>t.stop());recorder=null;await upload(n,new Blob(parts,{type:'audio/webm'}),'.webm')});
      recorder={media,button:b};media.start();b.textContent='Stop recording';b.classList.add('rec')},'alt');return b};
  const speak=(n)=>button('Generate voice',async()=>{
      if(!S.voice)throw Error('Generated voice is not installed yet. Close the studio, double-click setup-voice.bat, then start the studio again.');
      if(recorder)throw Error('Stop the recording first');
      if(v.audio[n]&&!confirm(`Replace the audio of scene ${n} with a generated voice?`))return;
      await api('/api/voice',{name,scene:n});await refresh()},'alt');
  const missing=v.scenes.map((_,i)=>i+1).filter(n=>!v.audio[n]);
  const speakAll=missing.length?button(`Generate voice for ${missing.length} scene${missing.length>1?'s':''} without audio`,async()=>{
      if(!S.voice)throw Error('Generated voice is not installed yet. Close the studio, double-click setup-voice.bat, then start the studio again.');
      for(const n of missing)await api('/api/voice',{name,scene:n});await refresh()},'alt'):null;
  const done=Object.keys(v.audio).length;
  box.append(card('2. Voice',h('p',{class:'sub'},`${done} of ${v.scenes.length} scenes have audio. Scenes without audio render silent. Record your own voice, or use Generate voice (a synthetic voice made on this PC; choose it in Settings).`),speakAll,
    v.scenes.map((s,i)=>h('div',{class:'scene'},h('b',{},`Scene ${i+1}: ${s.heading}`),h('p',{},s.narration||'(no narration)'),s.voice?h('p',{class:'sub',style:'margin:0'},'Voice line: '+s.voice):null,v.audio[i+1]?h('audio',{controls:true,preload:'none',src:`/media/${v.audio[i+1]}?v=${Date.now()}`}):null,record(i+1),speak(i+1),picker(i+1))),
    h('label',{},`Background music, optional${v.music?' (added)':''}. Use only music you have the right to use.`),picker('music')),
   card('3. Render',v.error?h('div',{class:'warn'},v.error):null,button('Render video',async()=>{if(recorder)throw Error('Stop the recording first');await api('/api/render',{name});await refresh()}),
    v.output?[h('video',{controls:true,src:`/media/${v.output}?v=${v.version}`}),h('p',{},h('a',{class:'btn alt',href:`/media/${v.output}`,download:name+'.mp4',style:'color:var(--acc)'},'Download MP4'),' ',h('a',{href:`/media/videos/${name}/output/captions.srt`,download:name+'.srt',style:'color:var(--acc)'},'Download captions (.srt)'))]:null),
   card('Edit scenes (advanced)',h('p',{class:'sub'},'Changing a narration or voice line sets aside that scene\'s old audio.'),h('textarea',{id:'raw',class:'code',spellcheck:'false'},v.raw),button('Save changes',async()=>{await api('/api/scenes',{name,raw:$('#raw').value});draw()},'alt')))}

async function loadChart(box){const path=csvPath;let d;try{d=await api('/api/table?path='+encodeURIComponent(path))}catch(e){box.append(e.message);return}
  if(!d.metrics.length){box.append(h('p',{},'No number columns were found in this file.'));return}
  const sel=select('metric',d.metrics.map(m=>[m,m]));sel.value=d.metrics.find(m=>/views|reach|plays/i.test(m))||d.metrics[0];const out=h('div');
  const paint=()=>{const m=sel.value,items=d.items.filter(i=>i.values[m]!=null).sort((a,b)=>b.values[m]-a.values[m]);
    const vals=items.map(i=>i.values[m]),sum=vals.reduce((a,b)=>a+b,0),n=vals.length,mid=Math.floor(n/2),median=n?(n%2?vals[mid]:(vals[mid-1]+vals[mid])/2):0,max=Math.max(...vals,0)||1,fmt=x=>x.toLocaleString('en-IN',{maximumFractionDigits:2});
    const rate=/%|percent|rate|average|avg|ctr/i.test(m);
    out.replaceChildren(h('div',{class:'stats'},h('div',{},'Rows with a value',h('b',{},String(n))),rate?null:h('div',{},'Total',h('b',{},fmt(sum))),h('div',{},'Median',h('b',{},fmt(median)))),h('h2',{},'Top 10 by '+m),...items.slice(0,10).map(i=>h('div',{class:'barrow'},h('span',{title:i.label},i.label),h('div',{class:'track'},h('div',{class:'fill',style:`width:${Math.max(0,i.values[m])/max*100}%`})),h('span',{},fmt(i.values[m])))))};
  sel.onchange=paint;box.append(field('Metric',sel),out);paint()}

function drawJobs(){const names={daily:"Today's ideas",niches:'Niche research',pack:'Content pack',series:'Series bible',episode:'Episode',video:'Scene writing',analyze:'Analysis',render:'Video render',voice:'Voice'};
  const shown=S.jobs.filter(j=>j.status!=='done').slice(-4);
  const openIds=new Set([...document.querySelectorAll('#jobs details[open]')].map(d=>d.dataset.id));
  $('#jobs').replaceChildren(...shown.map(j=>h('div',{class:'job '+j.status},`${names[j.kind]||j.kind}${j.scene?' (scene '+j.scene+')':''}: ${j.status}${j.error?' - '+j.error:''}`,j.log?h('details',{'data-id':j.id,open:openIds.has(j.id)},h('summary',{},'Details'),h('pre',{},j.log)):null)))}
function draw(){if(recorder)return;$('#view').replaceChildren(...views[tab]().filter(Boolean))}
function go(t){if(recorder){alert('Stop the recording first');return}tab=t;[...$('#nav').children].forEach(b=>b.classList.toggle('on',b.textContent===t));draw()}
async function refresh(redraw){S=await api('/api/state');let finished=false;
  for(const j of S.jobs){if(booted&&j.status==='done'&&seen[j.id]!=='done'){finished=true;
      const p=j.target.replace('library/','');if(j.kind==='video')videoName=p.split('/')[1];else if(j.kind!=='render'&&j.kind!=='voice')open_[{pack:'packs',analyze:'reports',episode:'series'}[j.kind]||j.kind]=p}
    seen[j.id]=j.status}
  booted=true;$('#warn').hidden=S.claude;$('#warn').textContent='Claude Code was not found on this computer. Install it, sign in, then restart the studio.';
  drawJobs();if(redraw||finished)draw()}

Object.keys(views).forEach(t=>$('#nav').append(h('button',{onclick:()=>go(t)},t)));
guard(async()=>{await refresh();go('Today')})();
let offline=false;setInterval(async()=>{try{await refresh();offline=false}catch(e){if(!offline){offline=true;$('#warn').hidden=false;$('#warn').textContent=e.message}}},3000);
let prompt_;addEventListener('beforeinstallprompt',e=>{e.preventDefault();prompt_=e;$('#install').hidden=false});
$('#install').onclick=()=>{prompt_?.prompt();$('#install').hidden=true};
if('serviceWorker'in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
