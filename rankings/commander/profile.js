import {commanderDirectory} from '../../shared/commanders.js';
const $=selector=>document.querySelector(selector);
const days=['Mon','Tue','Wed','Thu','Fri','Sat'];
const duelEvents=['Drone Day','Building Day','Research Day','Hero Day','Total Mobilization','Buster Day'];
const koreanEvents=['레이더 훈련','기지 건설','테크 연구','영웅 육성','전면 준비','적군 토벌'];
let korean=location.hash==='#ko';
const t=(en,ko)=>korean?ko:en;
const escapeText=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const points=n=>n.toLocaleString('en-US');
const compact=n=>n>=1e6?(n/1e6).toFixed(1)+'M':points(n);
const dayDate=(week,index)=>new Date(Date.parse(week)+index*86400000).toISOString().slice(0,10);
const stamp=(date,year=false)=>new Date(date).toLocaleDateString(t('en-US','ko-KR'),{
 timeZone:'UTC',month:t('short','numeric'),day:'numeric',year:year?'numeric':undefined
});
const eventName=i=>t(duelEvents,koreanEvents)[i];
const artwork={
 day:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
 week:'M3 5h18v16H3zM7 3v4m10-4v4M3 10h18M8 15l3 3 5-5',
 scores:'M3 3v18h18M8 16v-5m5 5V5m5 11V8',
 trains:'M5 16V5q0-3 7-3t7 3v11q0 2-2 2H7q-2 0-2-2M5 11h14M8 18l-4 4m12-4 4 4M9 14v1m6-1v1'
};
const icon=key=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+artwork[key]+'"/></svg>';
// CSV fields can contain quoted commas, line breaks and doubled quotes.
function readTrainMail(csv){
 const rows=[], field=/("(?:[^"]|"")*"|[^",\r\n]*)(,|\r?\n|$)/y;
 let row=[];
 while(field.lastIndex<csv.length){
  const match=field.exec(csv);
  if(!match)throw Error('Invalid train record');
  const [,value,separator]=match;
  row.push(value.startsWith('"')?value.slice(1,-1).replaceAll('""','"'):value);
  if(separator!==','){
   if(row.length!==4)throw Error('Invalid train columns');
   rows.push(row);
   row=[];
  }
 }
 if(rows.shift()?.join(',')!=='Arrival,Conductor,Player ID,Note'||!rows.length)throw Error('Missing train records');
 return rows;
}

async function read(url){
 const response=await fetch(url);
 if(!response.ok)throw Error(url);
 return url.endsWith('.csv')?response.text():response.json();
}

function commanderResults(id,weeks){
 let current=0,best=0,missed=0,zeros=0,dayRecord=null,weekRecord=null;
 const scores=[],calendar=[];
 for(const week of weeks){
  const results=week.days.map(day=>{
   if(!day)return null; // No capture. Streaks resume on the next recorded day.
   const score=day.get(id);
   if(!score){current=0;return null}
   scores.push(score);
   if(score.points>=week.min)current++;
   else{current=0;missed++}
   if(!score.points)zeros++;
   best=Math.max(current,best);
   if(!dayRecord||score.points>dayRecord.points)dayRecord=score;
   return score;
  });
  if(results.every(Boolean)){
   const total=results.reduce((sum,score)=>sum+score.points,0);
   if(!weekRecord||total>weekRecord.points)weekRecord={date:week.week,points:total};
  }
  calendar.push({week:week.week,results});
 }
 return {scores,calendar,current,best,missed,zeros,dayRecord,weekRecord};
}

function showCalendar(profile){
 const recent=profile.calendar.slice(-8);
 const recorded=recent.flatMap(w=>w.results).filter(Boolean);
 const hits=recorded.filter(s=>s.status==='hit').length;
 $('#consistency').textContent=profile.calendar.length>8?t('Last 8 weeks','최근 8주'):t('Consistency','목표 달성');
 $('#rate').textContent=recorded.length?t(hits+' of '+recorded.length+' days met minimum',recorded.length+'일 중 '+hits+'일 달성'):'';
 const labels={hit:t('Met','달성'),miss:t('Missed','미달'),zero:t('Zero','0점'),empty:t('No score recorded','기록 없음')};
 const grid=$('#calendar');
 grid.innerHTML='<small>'+t('Week','주')+'</small>'+t(days,['월','화','수','목','금','토']).map(d=>'<small>'+d+'</small>').join('');
 $('#info').textContent='';
 for(const {week,results} of recent){
  const date=document.createElement('span');
  date.className='week';
  date.textContent=stamp(week);
  grid.append(date);
  results.forEach((score,i)=>{
   const cell=document.createElement('button');
   const state=score?.status||'empty';
   cell.className='cell '+state;
   cell.textContent={hit:'✓',miss:'!',zero:'0',empty:'–'}[state];
   const info=[stamp(dayDate(week,i),true),eventName(i),labels[state]];
   if(score)info.push(points(score.points),t('Min ','최소 ')+compact(score.min));
   cell.setAttribute('aria-label',info.join(' · '));
   cell.setAttribute('aria-pressed','false');
   cell.onclick=()=>{
    const wasSelected=cell.getAttribute('aria-pressed')==='true';
    grid.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
    cell.setAttribute('aria-pressed',String(!wasSelected));
    $('#info').textContent=wasSelected?'':info.join(' · ');
   };
   grid.append(cell);
  });
 }
 $('#legend').innerHTML=Object.entries(labels).map(([state,label])=>'<span><i class="'+state+'"></i>'+label+'</span>').join('');
}

function recordCard(kind,title,record,caption){
 const score=record?' data-score="'+record.points+'" title="'+points(record.points)+'"':'';
 return '<article><b>'+icon(kind)+title+'</b><strong id="'+kind+'Record"'+score+'>'+
  (record?compact(record.points):'—')+'</strong><small>'+caption+'</small></article>';
}

function showDetails(selector,title,count,headers,rows){
 $(selector+' summary').innerHTML=icon(selector.slice(1))+title+'<small>'+count+'</small>';
 $(selector+' table').innerHTML='<thead><tr>'+headers.map(h=>'<th>'+h+'</th>').join('')+'</tr></thead><tbody>'+
  rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody>';
}

function render(id,data){
 const {currentName,weeks,trains}=data;
 const profile=commanderResults(id,weeks);
 const {scores,dayRecord,weekRecord,current,best,missed,zeros}=profile;
 const trips=trains?.filter(r=>r.id===id);
 const names=new Set([...scores.map(s=>s.name),...(trips||[]).map(r=>r.name)]);
 names.delete(currentName(id));
 document.documentElement.lang=t('en','ko');
 document.title=currentName(id)+' · KLZN';
 $('h1').textContent=currentName(id);
 $('#pick').textContent=t('Commander','지휘관');
 $('#lang').textContent=t('한국어','English');
 $('#title').textContent=t('Commander profile','지휘관 프로필');
 $('#alias').textContent=names.size?t('Also known as ','이전 이름 ')+[...names].join(', '):'';
 $('#current').textContent=current;
 $('#streakLabel').textContent=t('Current streak','현재 연속 기록');
 $('#streakNote').textContent=t(current===1?'day meeting minimum':'days meeting minimum','일 연속 최소 기준 달성');
 $('#stats').innerHTML=[
  ['best',best,t('Best streak','최장 연속')],
  ['missed',missed,t('Missed minimums','최소 기준 미달')],
  ['zeros',zeros,t('Zero days','0점 일수')]
 ].map(([key,n,label])=>'<div><strong id="'+key+'">'+n+'</strong><small>'+label+'</small></div>').join('');
 showCalendar(profile);
 $('#personal').textContent=t('Personal bests','개인 최고 기록');
 $('#records').innerHTML=recordCard('day',t('Highest day','최고 일일 점수'),dayRecord,
  eventName(dayRecord.index)+' · '+stamp(dayRecord.date))+
  recordCard('week',t('Highest week','최고 주간 점수'),weekRecord,
   weekRecord?t('Week of ','시작일 ')+stamp(weekRecord.date,true):t('No full week yet','완료한 주 없음'));
 const byDate=[...scores].reverse();
 showDetails('#scores',t('Scoring history','점수 기록'),t(scores.length+(scores.length===1?' day':' days'),scores.length+'일'),
  [t('Date','날짜'),t('VS day','이벤트'),t('KLZN rank','연맹 순위'),t('Points','점수')],
  byDate.map(s=>[stamp(s.date,true),eventName(s.index),'#'+s.rank,'<i class="'+s.status+'"></i>'+points(s.points)]));
 showDetails('#trains',t('Alliance Train','연맹 열차'),trips?t(trips.length+(trips.length===1?' trip':' trips'),trips.length+'회'):t('Unavailable','불러오기 실패'),
  [t('Arrival (ET)','도착일 (미국 동부)'),t('Conductor','차장')],
  (trips||[]).map(r=>[stamp(r.date,true),escapeText(r.name)]));
 $('footer').textContent=t('VS through '+stamp(scoresEnd(weeks),true)+'. Zero days count as missed minimums. Weekly records require six scored days.',
  stamp(scoresEnd(weeks),true)+' 기준. 0점도 미달에 포함됩니다. 주간 최고 기록은 6일 모두 기록된 주만 반영합니다.');
}

function scoresEnd(weeks){
 const last=weeks.at(-1);
 return dayDate(last.week,last.days.findLastIndex(Boolean));
}

async function start(){
 const [{weeks},directory,trainRows]=await Promise.all([
  read('../data/index.json'),read('../../data/players.json'),
  read('../../trains/data/alliance-trains.csv').then(readTrainMail).catch(()=>null)
 ]);
 const {canonicalId:canonical,currentName}=commanderDirectory(directory);
 const files=await Promise.all(weeks.map(w=>read('../data/weeks/'+w.week+'.json')));
 const ids=new Set();
 weeks.forEach((week,w)=>{
  week.days=Array(6).fill(null);
  for(const [day,rank,name,points,pid] of files[w].rows){
   const index=days.indexOf(day),id=canonical(pid);
   ids.add(id);
   const roster=week.days[index]??=new Map();
   roster.set(id,{name,index,rank,points,min:week.min,date:dayDate(week.week,index),
    status:points===0?'zero':points<week.min?'miss':'hit'});
  }
 });
 const trains=trainRows?.map(([date,name,pid])=>({date:date.slice(0,10),name,id:canonical(pid)})).reverse();

 const picker=$('select');
 for(const id of [...ids].sort((a,b)=>currentName(a).localeCompare(currentName(b))))picker.add(new Option(currentName(id),id));
 const url=new URL(location.href);
 const id=canonical(url.searchParams.get('id')||'P033');
 function update(){
  url.searchParams.set('id',picker.value);
  url.hash=korean?'ko':'';
  history.replaceState(null,'',url);
  $('#error').textContent='';
  render(picker.value,{currentName,weeks,trains});
 }
 picker.onchange=update;
 $('#lang').onclick=()=>{if(picker.value){korean=!korean;update()}};
 if(!ids.has(id)){picker.selectedIndex=-1;throw Error('Unknown commander')}
 picker.value=id;
 update();
}
start().catch(error=>{
 console.error(error);
 $('h1').textContent=t('Profile unavailable','프로필 없음');
 $('#error').textContent=t('Check the commander ID or reload the page.','지휘관 ID를 확인하거나 새로고침하세요.');
});
