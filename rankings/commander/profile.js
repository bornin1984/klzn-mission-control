import {activeDuelDate,allianceDuelHistory,duelDays as days,duelWeekCalendar} from '../../shared/alliance-duel.js';
import {readTrainMail,allianceTrainHistory} from '../../shared/alliance-trains.js';
import {loadAllianceRoles,allianceRoleBadge} from '../../shared/alliance-roles.js';
import {loadMemberStats,commanderAllianceStandings,commanderDirectory,getCommanderProfile} from '../../shared/commanders.js';
const $=selector=>document.querySelector(selector);

const duelEvents=['Drone Day','Building Day','Research Day','Hero Day','Total Mobilization','Buster Day'];
const koreanEvents=['레이더 훈련','기지 건설','테크 연구','영웅 육성','전면 준비','적군 토벌'];
let korean=location.hash==='#ko';
const t=(en,ko)=>korean?ko:en;
const escapeText=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const points=n=>n.toLocaleString('en-US');
const compact=n=>n>=1e6?(n/1e6).toFixed(1)+'M':points(n);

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
async function read(url){
 const response=await fetch(url);
 if(!response.ok)throw Error(url);
 return url.endsWith('.csv')?response.text():response.json();
}

function showCalendar(profile,throughDate,strategyByWeek){
 const {weeks:recent,days:observedDays,hits}=profile.consistency;
 $('#consistency').textContent=profile.calendar.length>8?t('Last 8 weeks','최근 8주'):t('Consistency','목표 달성');
 $('#rate').textContent=observedDays?t(hits+' of '+observedDays+' days met minimum',observedDays+'일 중 '+hits+'일 달성'):'';
 const labels={hit:t('Met minimums','최소 기준 달성'),miss:t('Missed minimums','최소 기준 미달'),zero:t('Zero points','0점'),empty:t('Not on roster','명단에 없음'),unrecorded:t('Data not recorded','데이터 미기록'),upcoming:t('Upcoming','예정')};
 const symbols={hit:'✓',miss:'!',zero:'0',empty:'–',unrecorded:'?',upcoming:''};
 let active=activeDuelDate();
 const pending=[];
 const grid=$('#calendar');
 grid.innerHTML='<small>'+t('Week','주')+'</small>'+t(days,['월','화','수','목','금','토']).map(d=>'<small>'+d+'</small>').join('');
 $('#info').textContent='';
 function enableDetails(button){
   button.setAttribute('aria-pressed','false');
   button.onclick=()=>{
    const wasSelected=button.getAttribute('aria-pressed')==='true';
    grid.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
    button.setAttribute('aria-pressed',String(!wasSelected));
    $('#info').textContent=wasSelected?'':button.getAttribute('aria-label');
   };
 }
 for(const {week,results,capturedDays} of recent){
  const strategy=strategyByWeek[week];
  const label=strategy==='win'?t('Win week','승리 목표 주간'):strategy==='save'?t('Save week','저축 주간'):'';
  const date=document.createElement(label?'button':'span');
  date.className='week';
  date.textContent=stamp(week);
  if(label){
   date.title=label;
   date.setAttribute('aria-label',stamp(week,true)+' · '+label);
   const marker=document.createElement('b');
   marker.className='strategy '+strategy;
   marker.textContent=strategy==='win'?'W':'S';
   marker.setAttribute('aria-hidden','true');
   date.append(marker);
   enableDetails(date);
  }
  grid.append(date);
  let calendar=duelWeekCalendar(week,capturedDays,throughDate,active);
  const pendingCells=[];
  results.forEach((score,i)=>{
   const cell=document.createElement('button');
   function describeDay(){
    const {date:dateKey,state:capture}=calendar.days[i];
    const state=score?.status ?? (capture==='recorded'?'empty':capture==='missing'?'unrecorded':'upcoming');
    cell.className='cell '+state;
    cell.textContent=symbols[state];
    const label=capture==='active'?t('In progress','진행 중'):
     capture==='pending'?t('Not counted yet','아직 집계 안 됨'):labels[state];
    const info=[stamp(dateKey,true),eventName(i),label];
    if(score)info.push(points(score.points),t('Min ','최소 ')+compact(score.min));
    cell.setAttribute('aria-label',info.join(' · '));
    if(cell.getAttribute('aria-pressed')==='true')$('#info').textContent=cell.getAttribute('aria-label');
   }
   describeDay();
   if(cell.classList.contains('upcoming'))pendingCells.push(describeDay);
   enableDetails(cell);
   grid.append(cell);
  });
  if(pendingCells.length)pending.push(()=>{
   calendar=duelWeekCalendar(week,capturedDays,throughDate,active);
   pendingCells.forEach(refresh=>refresh());
  });
 }
 $('#legend').innerHTML=Object.entries(labels).map(([state,label])=>'<span><i aria-hidden="true" class="'+state+'">'+symbols[state]+'</i>'+label+'</span>').join('');
 return ()=>{
  const now=activeDuelDate();
  if(now===active)return;
  active=now;
  pending.forEach(refresh=>refresh());
 };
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

function showStandings(standings,member,daysRecorded){
 const group=$('#standings'), info=$('#standingInfo');
 group.hidden=!standings;
 if(!standings)return;
 group.setAttribute('aria-label',t('Alliance rankings','연맹 내 순위'));
 group.replaceChildren();
 info.textContent='';
 for(const [key,label] of [['power',t('Power','전투력')],['kills',t('Kills','처치 수')],
                           ['total',t('Total VS','누적 VS')],['avg',t('Avg VS','평균 VS')]]){
  const result=standings[key];
  const button=document.createElement('button');
  button.innerHTML='<strong>'+(result?'#'+result.position:'—')+'</strong><small>'+label+'</small>';
  group.append(button);
  button.disabled=!result;
  if(!result)continue;
  const {position,count,value}=result;
  const amount=key==='power'?member.power:points(value);
  const period=key==='avg'?t(' · '+daysRecorded+' VS days',' · VS '+daysRecorded+'일'):'';
  const detail=label+' · '+amount+period+' · '+t('#'+position+' of '+count,count+'명 중 '+position+'위');
  button.title=detail;
  button.setAttribute('aria-pressed','false');
  button.setAttribute('aria-controls','standingInfo');
  button.onclick=()=>{
   const open=button.getAttribute('aria-pressed')==='true';
   group.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
   button.setAttribute('aria-pressed',String(!open));
   info.textContent=open?'':detail;
  };
 }
}

function render({standings,allianceRole,member,name,aliases:names,allianceDuel:profile,trips,throughDate,strategyByWeek}){
 const {scores,dayRecord,weekRecord,current,best,missed,zeros}=profile;
 document.documentElement.lang=t('en','ko');
 document.title=name+' · KLZN';
 $('h1').textContent=name;
 if(allianceRole)$('h1').append(allianceRoleBadge(allianceRole,korean));
 const kills=member?.kills;
 $('#killsMetric').hidden=!kills;
 $('.highlights').classList.toggle('paired',!!kills);
 if(kills){
  $('#killsLabel').textContent=t('Total kills','총 처치 수');
  $('#totalKills').textContent=points(kills.total);
  $('#killsNote').textContent=kills.observedOn?stamp(kills.observedOn,true):
   t('Week of '+stamp(kills.week,true),stamp(kills.week,true)+' 주간');
 }
 const joined=member?.joined;
 $('#memberStats').hidden=!member?.observedOn&&!joined?.approximateJoinDate;
 $('.readings').hidden=$('#memberUpdated').hidden=!member?.observedOn;
 $('#joined').hidden=!joined?.approximateJoinDate;
 $('#joinedNote').hidden=true;
 $('#joined').setAttribute('aria-expanded','false');
 if(joined?.approximateJoinDate){
  $('#joinedLabel').textContent=joined.source==='estimate'?t('Joined ~','가입일 약'):t('Joined','가입일');
  $('#joinedDate').dateTime=joined.approximateJoinDate;
  $('#joinedDate').textContent=stamp(joined.approximateJoinDate,true);
  const asOf=stamp(joined.observedOn,true);
  $('#joinedNote').textContent=joined.source==='estimate'
   ?t('Provisional alliance join date','연맹 가입일 임시 추정치'):t(
   'Approximate alliance join date · '+joined.daysAgo+(joined.daysAgo===1?' day':' days')+' as of '+asOf,
   '연맹 가입일 추정치 · '+asOf+' 기준 가입 '+joined.daysAgo+'일');
  $('#joined').onclick=()=>{
   $('#joinedNote').hidden=!$('#joinedNote').hidden;
   $('#joined').setAttribute('aria-expanded',String(!$('#joinedNote').hidden));
  };
 }
 if(member?.observedOn){
  const olderDate=key=>member.dates?.[key]&&member.dates[key]!==member.observedOn?' · '+stamp(member.dates[key],true):'';
  $('#powerLabel').textContent=t('Power','전투력')+olderDate('power');
  $('#hqLabel').textContent=t('HQ','본부')+olderDate('hqLevel');
  $('#power').textContent=member.power||'—';
  $('#hqLevel').textContent=member.hqLevel||'—';
  $('#memberUpdated').dateTime=member.observedOn;
  $('#memberUpdated').textContent=t('Last updated ','최근 업데이트 ')+stamp(member.observedOn,true);
 }
 $('#back').setAttribute('aria-label',t('Back','뒤로'));
 $('#back').href=t('../','../#/ko');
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
 showStandings(standings,member,scores.length);
 const refreshCalendar=showCalendar(profile,throughDate,strategyByWeek);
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
  (trips||[]).map(r=>[stamp(r.date.slice(0,10),true),escapeText(r.name)]));
 $('footer').textContent=t('VS through '+stamp(throughDate,true)+'. Zero days count as missed minimums. Weekly records require six scored days.',
  stamp(throughDate,true)+' 기준. 0점도 미달에 포함됩니다. 주간 최고 기록은 6일 모두 기록된 주만 반영합니다.');
 return refreshCalendar;
}

// Use the previous entry only for a return to our rankings or trains page.
const source=document.referrer && new URL(document.referrer);
if(history.length>1 && source && ['../','../../trains/'].some(path=>{
 const page=new URL(path,location.href);
 return source.origin===page.origin && [page.pathname,page.pathname+'index.html'].includes(source.pathname);
})){
 $('#back').onclick=event=>{
  if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
  event.preventDefault();
  history.back();
 };
}

async function start(){
 const [{weeks,strategyByWeek={}},directory,trainRows]=await Promise.all([
  read('../data/index.json'),read('../../data/players.json'),
  read('../../trains/data/alliance-trains.csv').then(readTrainMail).catch(()=>null)
 ]);
 const commanders=commanderDirectory(directory);
 const [files,commanderAllianceRole,memberStats]=await Promise.all([
  Promise.all(weeks.map(w=>read('../data/weeks/'+w.week+'.json'))),
  loadAllianceRoles(commanders).catch(()=>null),
  loadMemberStats().catch(()=>null)
 ]);
 const duel=allianceDuelHistory(weeks,files,commanders);
 const trains=trainRows ? allianceTrainHistory(trainRows,commanders) : null;
 const url=new URL(location.href);
 const id=commanders.canonicalId(url.searchParams.get('id')||'P033');
 if(!duel.ids.has(id))throw Error('Unknown commander');
 const profile=getCommanderProfile(id,{directory:commanders,duel,trains,memberStats});
 const standings=commanderAllianceStandings(id,duel,memberStats);
 let refreshCalendar;
 function update(){
  url.searchParams.set('id',id);
  url.hash=korean?'ko':'';
  history.replaceState(null,'',url);
  refreshCalendar=render({...profile,standings,strategyByWeek,allianceRole:commanderAllianceRole?.(id)});
 }
 $('#lang').onclick=()=>{korean=!korean;update()};
 update();
 window.addEventListener('focus',()=>refreshCalendar());
 setInterval(()=>refreshCalendar(),60000);
}
start().catch(error=>{
 console.error(error);
 $('h1').textContent=t('Profile unavailable','프로필 없음');
 $('#error').textContent=t('Check the commander ID or reload the page.','지휘관 ID를 확인하거나 새로고침하세요.');
});
