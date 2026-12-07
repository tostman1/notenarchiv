import {scoreTypes,scoreCases,resolveScore,realCorpus} from "./score-data.mjs";
import {fixtures,id,selectOutputKind,invalidateOutputAcknowledgement} from "./data.mjs";
import {viewer} from "./viewer.mjs";
import {heading,h,button,link,select,status,empty,input,attr,tableGrid} from "./ui.mjs";
export {scoreCases};
const options=values=>values.map(x=>[x,x]);
const available=await fetch("/corpus-manifest.json").then(r=>r.json()).then(rows=>new Set(rows.map(r=>r.id))).catch(()=>new Set());

export function archiveScores(s,w) {
  if(w.noScore&&!w.scores?.length)return empty("Keine Partitur vorgesehen","Für dieses Werk ist die Partitur als nicht erforderlich eingestellt.",link("Werk bearbeiten","archiv/"+w.id+"/bearbeiten","settings","btn"));
  const versions=(w.scores||[]).filter(e=>e.confirmed);
  const edition=versions.find(e=>e.id===s.tabs["score:"+w.id])||versions.find(e=>e.id===w.scorePreference)||versions[0];
  const real=realCorpus.find(e=>e.id===s.forms.realScore&&available.has(e.id));
  const corpus=realCorpus.filter(e=>available.has(e.id));
  if(!edition&&!real&&!corpus.length)return empty("Keine Partitur erfasst","Prüfe eine Partitur im Eingang.",link("Zum Eingang","eingang","inbox","btn"));
  const vId=real?"real-"+real.id:"score-view-"+edition?.id;
  const key=real?.id||edition?.pdf;
  const fixture=fixtures[key], total=fixture?.pages || (real?.id==="elCapitan"?4:undefined);
  const locations=fixture?.score && fixture.pages>=3 ? [[1,"I · Eröffnung"],[3,"II · Mittelteil"],...(fixture.pages>=5?[[5,"III · Finale"]]:[])] : [];
  return `<div class="panel-head stack"><div class="inline">
    ${versions.length?select("Partiturausgabe","scoreEdition:"+w.id,versions.map(e=>[e.id,e.type+" · "+e.label]),edition?.id):"<p>Für dieses Werk fehlt eine bestätigte Partitur.</p>"}
    ${edition?button(w.scorePreference===edition.id?"Bevorzugte Ausgabe":"Als bevorzugt speichern","score-prefer",w.id,{glyph:"check",disabled:w.scorePreference===edition.id||!!real}):""}
    </div><div class="inline">${real?status(real.type):edition?status(edition.type):""}
    ${edition&&!real?`<span class="chip">Revision ${edition.revision}</span><span class="chip">${h(fixture.label)}</span>`:""}
    ${!real&&locations.length?select("Satz / Abschnitt","scoreMovement:"+vId,locations,s.forms["scoreMovement:"+vId]||1):""}
    </div></div>
    ${key?viewer(key,vId,s,{label:real?"Historische Vergleichsquelle · "+real.title:"Partitur · Originalformat",total,expanded:s.expanded===vId,
      fit:"reading",footer:real?h(real.edition):"Partiturmaterial · Instrumentennamen dienen der Orientierung"}):""}
    <footer class="panel-foot"><span>Historische Vergleichsquellen</span>
      ${corpus.length?select("Vergleichsdokument","realScore",[["","Keine Vergleichsquelle"],...corpus.map(e=>[e.id,e.type+" · "+e.title])],real?.id||""):"<span>Lokal nicht vorbereitet</span>"}
      ${key?button("PDF","download-fixture",key,{glyph:"export"}):""}</footer>`;
}
export function reviewRole(q) {
  return `${q.role ? '<p class="info">Instrumentennamen in einer Partitur sind Erkennungsbelege. Der Stimmenbestand wird nur durch bestätigte Einzelstimmen ergänzt.</p>' : ""}
    ${select("Dokumentrolle","reviewRole:"+q.id,options(["Unklar","Einzelstimme","Partitur"]),q.role||"Einzelstimme",q.status==="Freigegeben"?"disabled":"")}
    ${q.role==="Partitur"?select("Partiturart","reviewScoreType:"+q.id,[["","Bitte auswählen"],...options(scoreTypes)],q.scoreType,q.status==="Freigegeben"?"disabled":""):""}`;
}
export function regionRole(q,r) {
  return select("Dokumentrolle der Region","regionRole:"+q.id+":"+r.id,options(["Einzelstimme","Partitur"]),r.role||"Einzelstimme")+
    (r.role==="Partitur"?select("Partiturart der Region","regionScoreType:"+q.id+":"+r.id,[["","Bitte auswählen"],...options(scoreTypes)],r.scoreType):"");
}
export function projectScores(s,p) {
  if(p.noScores)return `<section class="surface stack"><h2>Keine Partituren</h2><p>Für dieses Projekt sind keine Partituren vorgesehen.</p>${button("Projekt bearbeiten","edit-project",p.id)}</section>`;
  const rows=p.positions.filter(slot=>slot.work).map(slot=>({slot,number:p.positions.indexOf(slot)+1,...resolveScore(p,slot,s.works)}));
  const missing=rows.filter(v=>!["Bereit","Nicht vorgesehen"].includes(v.state));
  return `<section class="surface stack"><div class="section-head"><div><h2>Dirigat und Partituren</h2><p>${p.conductor?"Dirigat: "+h(p.conductor.name):"Dirigat noch offen"}</p></div>
  ${button("Dirigat zuweisen","score-conductor","",{glyph:"plus"})}</div>
  <div class="inline">${status(missing.length?missing.length+" offene Partitur(en)":"Partituren vollständig",missing.length?"warn":"good")}
    ${p.conductor?`<span class="chip">${h(p.conductor.types.join(" · "))}</span>`:""}
    ${button("Dirigiermappe vorbereiten","score-output","",{kind:"primary",disabled:!p.conductor,glyph:"export"})}</div>
  ${tableGrid(s,"project-scores",[
    {id:"work",label:"Position / Werk",value:v=>v.work?.title||"",cell:v=>v.number+". "+h(v.work?.title),width:180},
    {id:"status",label:"Verfügbarkeit",value:v=>v.state,cell:v=>status(v.state),facet:true},
    {id:"edition",label:"Effektive Ausgabe",value:v=>v.edition?.type||"",width:220,
      cell:v=>h(v.edition?.type||"–")+`<small>${h(v.edition?.label||v.source)}${v.edition?" · "+h(v.source):""}</small>`},
    {id:"actions",label:"Aktionen",width:250,cell:v=>`<div class="actions">${button("Ausgabe wählen","score-choice",v.slot.id,{disabled:v.state==="Nicht vorgesehen"})}${button("Im Archiv ansehen","score-archive",v.work?.id)}${v.work?.id==="w3"&&v.state==="Fehlt"?button("Quelle prüfen","score-review",p.id):""}</div>`},
  ],rows,{label:"Projektpartituren"})}</section>`;
}
export function scoreModal(kind,value,{s,project:p}){
  if(kind==="score-conductor")return ["Dirigat zuweisen",select("Dirigierende Person","person",[["","Bitte auswählen"],...s.members.filter(m=>m.active).map(m=>[m.id,m.name])],p?.conductor?.id)+
    select("Benötigtes Partiturmaterial","scoreRequirement",[["","Alle bestätigten Partiturarten"],...options(scoreTypes)],p?.conductor?.types.length===1?p.conductor.types[0]:""),"Speichern"];
  if(kind==="score-choice"){
    const slot=p?.positions.find(slot=>slot.id===value), work=s.works.find(w=>w.id===slot?.work);
    if(!work)return null;
    const editions=(work.scores||[]).filter(e=>e.confirmed);
    return ["Partiturausgabe für "+work.title,`<p>Eine explizite Wahl bleibt an diese Position gebunden. Bei einem Stückwechsel wird eine inkompatible Wahl sichtbar.</p>`+
      select("Ausgabe","edition",[["","Archivwahl übernehmen"],...editions.map(e=>[e.id,e.type+" · "+e.label+(p.conductor&&!p.conductor.types.includes(e.type)?" (unvereinbar)":"")])],p.scoreOverrides?.[value]||""),"Übernehmen"];
  }
}
function editProject(s,p) {
  p.revision++;
  invalidateOutputAcknowledgement(s,p.id);
  s.forms.outputPreview="";
}
export function scoreSubmit(kind,value,v,{s,project:p,closeDialog,render,announce},reject){
  if(kind==="score-conductor"){
    const person=s.members.find(m=>m.id===v.person&&m.active);
    if(!person){reject("Bitte eine aktive Person auswählen.");return true;}
    p.conductor={id:person.id,name:person.name,types:v.scoreRequirement?[v.scoreRequirement]:scoreTypes.slice()};
  } else if(kind==="score-choice"){
    const slot=p.positions.find(slot=>slot.id===value),work=s.works.find(w=>w.id===slot?.work);
    const edition=(work?.scores||[]).find(e=>e.id===v.edition&&e.confirmed);
    if(v.edition&&(!edition||p.conductor&&!p.conductor.types.includes(edition.type))){
      reject("Diese Ausgabe ist für die gewählte Besetzung oder Partiturart unvereinbar.");return true;
    }
    p.scoreOverrides||={};
    if(edition)p.scoreOverrides[value]=edition.id;else delete p.scoreOverrides[value];
  } else return false;
  editProject(s,p);closeDialog();render();announce("Partiturauswahl lokal gespeichert.");return true;
}
export function scoreAction(action,value,{s,project:p,goto,render,announce}) {
  if(action==="score-prefer"){
    const w=s.works.find(w=>w.id===value), key=s.tabs["score:"+value]||w.scores?.[0]?.id;
    if(w.scores?.some(e=>e.id===key&&e.confirmed)){w.scorePreference=key;announce("Partitur als bevorzugte Archiv-Ausgabe gespeichert.");}
    render();
  } else if(action==="score-output"){
    if(p.noScores)return true;
    if(s.forms["output:"+p.id]?.kind!=="Dirigiermappe")s.forms.outputPreview="";
    selectOutputKind(s,p,"Dirigiermappe");
    goto("projekte/"+p.id+"/ausgabe");
  } else if(action==="score-archive"){
    s.archiveTab="Partituren";s.forms.realScore="";goto("archiv/"+value);
  } else if(action==="score-review") {
    s.reviewReturn="projekte/"+value+"/partituren";goto("eingang/q9?filter=Alle");
  } else if(action==="score-scale-ack"){
    const d=s.forms["output:"+p.id];d.scaleAck=!d.scaleAck;render();
  } else return false;
  return true;
}
export function scoreField(key,value,{s,page},invalidate,changeRegions) {
  const [name,a,b]=key.split(":");
  if(name==="scoreEdition"){s.tabs["score:"+a]=value;s.forms.realScore="";return true;}
  if(name==="scoreMovement"){s.forms[key]=value;page(a).page=Number(value);return true;}
  if(name==="realScore"){s.forms.realScore=value;return true;}
  if(name==="reviewRole"||name==="reviewScoreType"){
    const q=s.queue.find(item=>item.id===a);
    if(q&&q.status!=="Freigegeben"){q[name==="reviewRole"?"role":"scoreType"]=value;invalidate(q);}
    return true;
  }
  if(name==="regionRole"||name==="regionScoreType"){
    const q=s.queue.find(item=>item.id===a), regions=q&&s.drafts[a]?.regions;
    if(q&&q.status!=="Freigegeben"){
      const base=regions||(q.pdf==="scoreMixed"?mixedRegions(q):[]);
      changeRegions(q,base.map(r=>r.id===b?{...r,[name==="regionRole"?"role":"scoreType"]:value}:r));
    }
    return true;
  }
  return false;
}
export function mixedRegions(q) {
  return [
    {id:"score-left",label:"Partiturbereich",role:"Partitur",scoreType:"Vollpartitur",page:1,x:1,y:2,w:48,h:95,voice:0},
    {id:"part-right",label:"Einzelstimme",role:"Einzelstimme",page:1,x:51,y:2,w:48,h:95,voice:q.voice},
  ];
}
export function scoreScenario(key,{s,goto}) {
  if(key==="M"){s.archiveTab="Partituren";s.forms.realScore="";goto("archiv/w1",true);}
  else if(key==="N"){s.tabs["review:q9"]="Zuordnung";goto("eingang/q9?filter=Alle",true);}
  else if(key==="O"){s.tabs["review:q10"]="Regionen";goto("eingang/q10?filter=Alle",true);}
  else if(key==="P")goto("projekte/conductor/partituren",true);
  else return false;
  return true;
}
