// CSV fields can contain quoted commas, line breaks and doubled quotes.
export function readTrainMail(csv){
 // A trailing comma starts an empty Note. Let the field parser finish that row.
 if(csv.endsWith(','))csv+='\n';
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

export function allianceTrainHistory(rows,directory){
 const conductors=new Map();
 // The verified CSV is oldest first. Group newest first to keep the latest train at index zero.
 for(const [date,name,playerId] of [...rows].reverse()){
  const id=directory.canonicalId(playerId);
  const key=id||'unmatched:'+name;
  if(!conductors.has(key))conductors.set(key,{
   id, name:directory.currentName(id)||name,trips:[],
   get count(){return this.trips.length},
   get date(){return this.trips[0].date}
  });
  conductors.get(key).trips.push({date,name});
 }
 return {
  since:rows[0][0],
  conductors:[...conductors.values()],
  tripsForCommander(id){return conductors.get(directory.canonicalId(id))?.trips ?? []}
 };
}
