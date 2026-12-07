import {demo,id,voices,editions,fixtures,resolve,availableParticipants,orchestraNames,inspection,selectOutputKind,invalidateOutputAcknowledgement} from "./data.mjs";
import {home,archive,review,settings,launcher,workWorkspace,masterData,openCount,addWork,regionsFor,filteredQueue,archiveGroups,archiveColumns,archiveSort,archiveFacets,regionNameKey,uniqueRegionName} from "./views.mjs";
import {projects,projectTabs,exportView,sampleHistory,makeOutput,outputPages,printProfileFields,updateProject,presets,matrixRows,matrixColumnSize,matrixRowSize} from "./projects.mjs";
import {renderViewers,sourceText,sourceCanvas,pageRegionText} from "./viewer.mjs";
import {scanDefaults,scanProfiles,scanValues,notationRegions,regionBlockers,regionPoints,validRegionPoints,printProfile,encode,zipFiles,preparedPage,regionPage,registerRegionFixtures,isRegionFixture,fixturePdf,contentsOptions,paperKinds,scanRanges,tonePresets,shiftScanEdge} from "./pdf.mjs";
import {button,h,icon,input,select,voiceSelect,notationSelect,tool,attr,option,normalized,cycleSort} from "./ui.mjs";
import {scoreAction,scoreField,scoreModal,scoreSubmit,scoreScenario} from "./scores.mjs";

const storage="notenarchiv-prototype-v1", $=selector=>document.querySelector(selector);
const workspace=$("#workspace"), dialog=$("#dialog"), rail=$("#rail"), bar=$("#bar");
const nav=[["übersicht","Übersicht","home"],["archiv","Notenarchiv","archive"],["eingang","Eingang und Prüfung","inbox"],
  ["projekte","Projekte","projects"],["ausgaben","Ausgaben","export"],["stammdaten","Stammdaten","list"],["einstellungen","Einstellungen","settings"]];
let s;
try {const saved=JSON.parse(localStorage.getItem(storage));s=saved?.version===1?saved:demo();} catch {s=demo();}
let route=[], generated={}, modal=null, noticeTimer, baseHash, drag;
registerRegionFixtures(s.drafts);
const scroll=new Map(), totals=new Map();
document.addEventListener("pdfrenderdata",event=>totals.set(event.detail.id,event.detail.total));
const save=()=>localStorage.setItem(storage,JSON.stringify(s));
const project=()=>s.projects.find(p=>p.id===s.projectId);
const queueItem=key=>s.queue.find(q=>q.id===key);
const currentQ=()=>filteredQueue(s).find(q=>q.id===s.reviewId)??filteredQueue(s)[0];
const draft=key=>s.drafts[key]||={};
const page=key=>s.pages[key]||={};
const toggle=(array,value)=>array.includes(value)?array.filter(x=>x!==value):[...array,value];
const context=()=>({s,project:project(),generated,route,announce,goto,openDialog,closeDialog,render,draft,page});
function announce(text) {
  $("#notice").textContent=text;clearTimeout(noticeTimer);
  noticeTimer=setTimeout(()=>{$("#notice").textContent="";},4800);
}
function download(name,data,mime="application/pdf") {
  const url=URL.createObjectURL(new Blob([data],{type:mime}));
  const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function goto(path,replace=false) {
  if(location.hash.slice(1)===path){readRoute();return;}
  if(replace){history.replaceState(null,"","#"+path);readRoute();}
  else location.hash=path;
}
const matrixDefaults={matrixCell:"",matrixPage:0,matrixCol:0,matrixQuery:"",matrixMissing:false,matrixPerson:"",
  matrixBatch:[],matrixBatchMode:false,matrixFromPreflight:false,matrixPinned:""};
function openMatrixCell(p,key){
  const [slotId,personId]=key.split(":");
  const index=p.participants.findIndex(member=>member.id===personId);
  if(index<0||!p.positions.some(slot=>slot.id===slotId&&slot.work))return;
  s.matrixCell=key;s.matrixBatchMode=false;s.matrixPerson=personId;
  s.matrixCol=Math.floor(index/matrixColumnSize(s));
  s.matrixPinned="";
  if(!matrixRows(s,p).some(slot=>slot.id===slotId))s.matrixPinned=slotId;
  const row=matrixRows(s,p).findIndex(slot=>slot.id===slotId);
  s.matrixPage=Math.floor(row/matrixRowSize);
}
function readRoute() {
  const [path,query]=(location.hash.slice(1)||"archiv").split("?");
  route=path.split("/").map(part=>{try{return decodeURIComponent(part);}catch{return part;}});
  const [locationName,key,tab]=route, params=new URLSearchParams(query);
  if(locationName==="szenario"){startScenario(key);return;}
  if(locationName==="archiv"&&s.works.some(w=>w.id===key)){
    s.archiveId=key;
    if(params.has("result")){
      const work=s.works.find(w=>w.id===key), pdf=params.get("result");
      const score=work.scores?.find(item=>item.pdf===pdf);
      const part=Object.entries(work.publishedParts||{}).find(([,item])=>item.pdf===pdf);
      if(score){s.archiveTab="Partituren";s.forms.realScore="";s.tabs["score:"+key]=score.id;}
      if(part){
        const [voice,notation]=part[0].split(":");
        s.archiveTab="Stimmen";s.archiveVoice=Number(voice);s.tabs["notation:"+key]=notation;page("arc-"+key).page=1;
      }
    }
  }
  if(locationName==="eingang"){if(params.has("filter"))s.reviewFilter=params.get("filter");if(queueItem(key))s.reviewId=key;}
  if(locationName==="projekte"&&s.projects.some(p=>p.id===key)){
    if(s.projectId!==key){
      const saved=s.forms.matrixWorkspaces||={};
      saved[s.projectId]=Object.fromEntries(Object.keys(matrixDefaults).map(field=>[field,s[field]]));
      Object.assign(s,matrixDefaults,saved[key]);
    }
    s.projectId=key;
    const i=["liste","personen","matrix","ausgabe","partituren"].indexOf(tab);
    if(i>=0)s.projectTab=projectTabs[i];
    if(params.has("missing"))s.matrixMissing=true;
    if(params.has("preflight"))s.matrixFromPreflight=true;
    if(tab==="matrix"&&params.has("cell"))openMatrixCell(project(),params.get("cell"));
  }
  if(locationName==="einstellungen"&&key)s.settingsTab=key;
  if(baseHash!==location.hash){s.expanded="";baseHash=location.hash;window.scrollTo(0,0);}
  if(modal)closeDialog();
  render(false);
}
window.addEventListener("hashchange",readRoute);
function startScenario(key) {
  s.selectedCase=key;s.reviewReturn=null;
  if(scoreScenario(key,context()))return;
  switch(key){
    case "A":s.mode="Einfach";s.tabs["review:q1"]="Zuordnung";return goto("eingang/q1?filter=Alle",true);
    case "B":s.tabs["review:q2"]="Regionen";return goto("eingang/q2?filter=Alle",true);
    case "C":s.mode="Experte";return goto("eingang/q3?filter=Offen",true);
    case "D":goto("projekte",true);openDialog("new-project");return;
    case "E":case "F":
      Object.assign(s,{projectId:"summer",matrixPage:0,matrixCol:0,matrixMissing:key==="F",matrixCell:"summer-s0:m"+(key==="F"?0:1)});
      return goto("projekte/summer/matrix"+(key==="F"?"?missing=1":""),true);
    case "G": {
      let output=s.exports.find(o=>o.demoHistory);
      if(!output){output=sampleHistory(s);if(output){output.demoHistory=true;s.exports.unshift(output);}}
      if(output){s.forms.historyId=output.id;s.forms.historySlot=output.assignments[0]?.slot||"";}
      s.forms.historySheet="";s.forms.historyMode="work";return goto("ausgaben",true);
    }
    case "H":s.forms.replace="summer-s1";return goto("projekte/summer/liste",true);
    case "I":return goto("ausgaben/druckvorschau",true);
    case "J":s.archiveTab="Stimmen";s.archiveVoice=0;return goto("archiv/w12",true);
    case "K":s.mode="Einfach";s.tabs["review:q8"]="Zuordnung";return goto("eingang/q8?filter=Alle",true);
    case "L":return goto("eingang/q5?filter=Probleme",true);
    default:return goto("szenarien",true);
  }
}
function shell() {
  const current=nav.find(n=>n[0]===route[0]);
  document.body.dataset.mode=s.mode;$("#shell").classList.toggle("collapsed",!!s.collapsed);
  rail.innerHTML=`<a href="#übersicht" class="logo" aria-label="Notenarchiv Übersicht"><span class="logo-icon">${icon("book")}</span><span class="rail-text"><b>Notenarchiv</b><small>Marschbuch &amp; Konzertmappe</small></span></a>
  <nav class="nav-group"><div class="nav-title rail-text">Arbeitsbereiche</div>${nav.map(([key,label,glyph])=>
    `<a href="#${key}" title="${h(label)}" aria-label="${h(label)}" class="nav-link ${route[0]===key?"active":""}" ${route[0]===key?'aria-current="page"':""}>${icon(glyph)}<span class="rail-text">${h(label)}</span>${key==="eingang"?`<span class="nav-count rail-text">${openCount(s)}</span>`:""}</a>`).join("")}</nav>
  <div class="nav-group"><div class="nav-title rail-text">Erprobung</div><a href="#workflows" class="nav-link ${["workflows","szenarien"].includes(route[0])?"active":""}" title="Workflows" aria-label="Workflows">${icon("bolt")}<span class="rail-text">Workflows</span></a>
  <button class="nav-link" type="button" style="background:transparent" ${attr("feedback")} title="Rückmeldung" aria-label="Rückmeldung">${icon("help")}<span class="rail-text">Rückmeldung</span></button></div>
  <div class="rail-bottom"><div class="rail-footer rail-text">UX-Prototyp · Testdaten</div></div>`;
  bar.innerHTML=`<div class="crumb">${tool("Seitenleiste umschalten","panel","collapse-rail")}<span class="wide-only">Arbeitsplatz</span>${icon("right")}<strong>${h(current?.[1]||"Workflows")}</strong></div>
  <div class="bar-tools">${tool("Archivsuche öffnen","search","global-search")}${tool("Verarbeitungsprobleme anzeigen","bell","notifications")}
    <span class="bar-divider"></span><label class="mode"><span>Ansicht</span><select data-key="mode" aria-label="Erlebnismodus">${["Einfach","Standard","Experte"].map(x=>option(x,x,s.mode)).join("")}</select></label>
    <span class="avatar" title="Demo-Archivistin" aria-label="Demo-Archivistin">DA</span></div>`;
}
function screen() {
  switch(route[0]){
    case "übersicht":return home(s);
    case "eingang":return review(s,generated);
    case "projekte":return projects(s,route[1]?project():null,generated);
    case "ausgaben":return exportView(s,generated,route);
    case "einstellungen":return settings(s);
    case "stammdaten":return masterData(s);
    case "workflows":case "szenarien":return launcher(s);
    case "archiv":if(route[2]==="bearbeiten")return workWorkspace(s,s.works.find(w=>w.id===route[1]));return archive(s);
    default:return archive(s);
  }
}
function focusSnapshot() {
  const el=document.activeElement;
  if(!el?.matches("[data-key],[data-act],.paper-area"))return null;
  return {key:el.dataset.key,act:el.dataset.act,value:el.dataset.value,inBar:!!el.closest("#bar"),
    pdf:el.matches(".paper-area")?el.closest("[data-viewer]")?.dataset.viewer:null,
    start:el.selectionStart,end:el.selectionEnd};
}
function restoreFocus(old) {
  if(!old)return;
  const container=old.inBar?bar:workspace;
  const match=old.pdf?[...container.querySelectorAll("[data-viewer]")].find(el=>el.dataset.viewer===old.pdf)?.querySelector(".paper-area"):
    [...container.querySelectorAll("[data-key],[data-act]")].find(el=>old.key?el.dataset.key===old.key:el.dataset.act===old.act&&el.dataset.value===old.value);
  if(!match||match.disabled)return;
  match.focus({preventScroll:true});if(Number.isInteger(old.start))match.setSelectionRange(old.start,old.end);
}
function render(withFocus=true) {
  const priorCoordinates=workspace.querySelector(".region-coordinates");
  const coordinatesOpen=priorCoordinates?.open&&priorCoordinates.querySelector("[data-key]")?.dataset.key;
  const focus=withFocus?focusSnapshot():null;
  for(const el of workspace.querySelectorAll("[data-scroll]"))scroll.set(el.dataset.scroll,[el.scrollTop,el.scrollLeft]);
  generated={};shell();workspace.innerHTML=screen();
  if(coordinatesOpen){
    const details=workspace.querySelector(".region-coordinates");
    if(details?.querySelector("[data-key]")?.dataset.key===coordinatesOpen)details.open=true;
  }
  for(const el of workspace.querySelectorAll("[data-scroll]")){const p=scroll.get(el.dataset.scroll);if(p){el.scrollTop=p[0];el.scrollLeft=p[1];}}
  for(const el of workspace.querySelectorAll("[data-viewer]"))totals.set(el.dataset.viewer,Number(el.querySelector(".page-count")?.textContent.split("/")[1])||1);
  restoreFocus(focus);save();
  void renderViewers(workspace,s,generated);
}
let resize;
window.addEventListener("resize",()=>{clearTimeout(resize);resize=setTimeout(render,180);});
function closeDialog(){dialog.close();modal=null;}
dialog.addEventListener("close",()=>{modal=null;});
function modalCopy(type,value) {
  const p=project();
  const score=scoreModal(type,value,context());if(score)return score;
  if(type==="reset")return ["Demo zurücksetzen","<p>Bearbeitete Demodaten, Ausgaben und gespeicherte Rückmeldungen dieses Browserprofils werden zurückgesetzt.</p>","Demodaten zurücksetzen"];
  if(type==="feedback")return ["Rückmeldung",`<p>Arbeitsbereich: ${h(route.join(" / "))} · Modus: ${h(s.mode)}</p>`+input("Bezug","component",value||$("h1")?.textContent)+
    '<label class="field"><span>Rückmeldung</span><textarea required name="feedbackText"></textarea></label>',"Lokal speichern"];
  if(type==="work-edit"){
    const w=s.works.find(w=>w.id===value)||{};
    return [value?"Werk bearbeiten":"Werk anlegen",input("Titel","title",w.title)+input("Komponist","composer",w.composer)+
      input("Arrangeur","arranger",w.arranger)+select("Gattung","genre",options(["Marsch","Konzertstück","Polka","Walzer","Fanfare","Sammlung"]),w.genre||"Marsch")+
      input("Spieldauer (mm:ss)","duration",w.duration||"2:00")+input("Stichwörter","tags",w.tags),"Speichern"];
  }
  if(type==="booklet-index"){
    const w=s.works.find(w=>w.id===value), number=Math.max(1,Math.min(125,Number(s.forms.bookletNumber)||87));
    const key=(s.archiveVoice>=27?"bass":"upper")+":"+number;
    const entry=w?.bookletEntries?.[key], natural=s.archiveVoice>=27?Math.ceil((number-1)/5)+1:Math.ceil(number/5);
    return ["Fundstelle für Stück "+number+" erfassen",`<p>Die Fundstelle verknüpft das Stück mit Seiten im vollständigen Originalheft.</p>`+
      input("Titel im Heft","title",entry?.title||"")+input("Erste Seite","first",entry?.first||natural,{type:"number",min:1,max:s.archiveVoice>=27?26:25})+
      input("Letzte Seite","last",entry?.last||natural,{type:"number",min:1,max:s.archiveVoice>=27?26:25}),"Speichern"];
  }
  if(type==="archive-add")return ["Zum Projekt hinzufügen",`<p>${value.split(",").length} ausgewählte(s) Werk(e) an die gemeinsame Stückliste anhängen.</p>`+
    select("Projekt","project",s.projects.filter(p=>!p.archived).map(p=>[p.id,p.title]),s.projectId),"Hinzufügen"];
  if(type==="new-project"||type==="edit-project"){
    const w=type==="edit-project"?p:null;
    const contents=contentsOptions(w?.contentsLayout);
    return [w?"Projekt bearbeiten":"Projekt anlegen",input("Projektname","title",w?.title)+
      select("Projektformat","type",options(["Marschbuch","Konzertmappe"]),w?.type||"Marschbuch")+
      select("Projektsymbol","emoji",[["","Standardsymbol"],...["🎵","🎺","🎼","🥁","🎷","🎶","📁","🎉"].map(x=>[x,x])],w?.emoji||"")+
      input("Projektordner (z. B. 2026/Sommer)","folder",w?.folder||"")+
      `<label class="inline"><input name="noScores" type="checkbox" ${w?.noScores?"checked":""}> Keine Partituren</label>
      <label class="inline"><input name="includeContents" type="checkbox" ${w?.includeContents!==false?"checked":""}> Inhaltsverzeichnis in Mappen</label>
      <fieldset class="setting-grid"><legend>Inhaltsverzeichnis</legend>
        ${select("Papierformat","contentsPaper",[["auto","Ausgabeformat übernehmen"],...paperKinds.filter(([key])=>key!=="layout"&&key!=="custom")],contents.paper)}
        ${select("Ausrichtung","contentsOrientation",[["auto","Papierausrichtung übernehmen"],["portrait","Hochformat"],["landscape","Querformat"]],contents.orientation)}
        ${select("Spalten","contentsColumns",[["auto","Automatisch"],["1","Eine Spalte"],["2","Zwei Spalten"]],contents.columns)}
        ${input("Schriftgröße (pt)","contentsFont",contents.fontSize||"",{type:"number",min:8,max:22,step:1,placeholder:"Automatisch"})}
        <small>Automatisch nutzt bei ausreichender Breite zwei Spalten im Querformat. Für Marschbücher sind 13 pt voreingestellt.</small></fieldset>`+
      (w?`<div class="actions">${button("Duplizieren","project-duplicate",w.id)}${button(w.archived?"Wieder aktivieren":"Archivieren","project-archive",w.id)}</div>`:""),"Speichern"];
  }
  if(type==="scan-profile"){
    const edit=scanDraft(value), existing=s.scanProfiles?.find(p=>p.id===edit.profile);
    return ["Scanprofil speichern",input("Profilname","title",existing?.name||"")+
      (existing?select("Speichern als","profileMode",[["update","Ausgewähltes Profil aktualisieren"],["new","Neues Profil"]],"update"):""),"Speichern"];
  }
  if(type==="review-new-work"){
    const proposal=draft(value).reviewProposal;
    if(!proposal?.title||queueItem(value)?.status==="Freigegeben")return null;
    return ["Neues Werk anlegen",input("Werktitel","title",proposal.title)+"<p>Die musikalische Zuordnung wird anschließend separat geprüft.</p>","Werk anlegen und zuordnen"];
  }
  if(type==="region-new-work"){
    const [key,region]=value.split(":"), proposal=s.drafts[key]?.regionProposal;
    if(!proposal?.textLayer||!proposal.newTitle||proposal.region!==region||queueItem(key)?.status==="Freigegeben")return null;
    return ["Neues Werk zur Bibliothek hinzufügen",input("Werktitel","title",proposal.newTitle)+
      "<p>Ein Werkdatensatz wird angelegt. Eine Stimme wird erst durch eine eigene Freigabe verfügbar.</p>","Werk anlegen und zuordnen"];
  }
  if(type==="participant-clear")return ["Alle Teilnehmenden entfernen","<p>Die gemeinsamen Stückpositionen bleiben erhalten. Persönliche Stimmenzuordnungen dieses Projekts werden entfernt.</p>","Alle entfernen"];
  if(type==="orchestra-edit")return ["Orchestergruppe anlegen",input("Name","title",""),"Speichern"];
  if(type==="import")return ["RAW-Quellen indizieren","<p>Die Demo verwendet vorbereitete RAW-Quellen. Indizierung und Erkennung werden simuliert.</p>"+
    select("Umfang","scope",options(["Ordner","Stapel","Einzeldatei"]),"Ordner")+
    select("Erkennung","recognition",options(["Textschicht und OCR","Nur Textschicht"]),"Textschicht und OCR"),"Indizierung simulieren"];
  if(type==="sessions")return ["Importverlauf",s.sessions.map(item=>`<p><strong>${h(item.scope)}</strong><br>${h(item.result)} · ${h(item.time)}</p>`).join("")||"<p>Starte eine Demo-Indizierung.</p>",null];
  if(["member-edit","guest-edit","participant-edit","matrix-batch"].includes(type)){
    const batch=type==="matrix-batch", master=type==="member-edit";
    const m=master?s.members.find(m=>m.id===value):p?.participants.find(m=>m.id===value);
    const voice=m?.voice??0;
    const label=batch?"Zellen gemeinsam zuordnen":master?"Mitglied bearbeiten":type==="guest-edit"?"Gast hinzufügen":"Projektzuordnung bearbeiten";
    return [label,(batch?`<p>${s.matrixBatch.length} Zellen werden gemeinsam auf Kompatibilität geprüft.</p>`:
      type==="participant-edit"?`<p><strong>${h(m?.name)}</strong></p>`:input("Name","title",m?.name))+
      voiceSelect("voice",voice,master?"Reguläre Stimme":"Projektstimme")+notationSelect("notation",voice,m?.notation||editions(voice)[0])+
      (batch?"":master?select("Orchestergruppe","ensemble",options(orchestraNames(s)),m?.ensemble||"Großes Orchester")+
        voiceSelect("alternateVoice",m?.alternateVoice??"","Alternative Stimme (optional)")+
        select("Status","active",[["true","Aktiv"],["false","Inaktiv"]],String(m?.active??true)):
        select("Musikalische Funktion (optional)","role",[["","Keine"],...["1","2","3","4"].map(x=>[x,"Rolle "+x])],m?.role||"")),"Speichern"];
  }
  if(type==="print-page-profile"){
    const [key,first,second]=value.split(":"),editor=s.forms.printEdits?.[key];
    if(!editor)return null;
    const place=editor.placements[first+":"+second];
    const old=s.exports.find(o=>key.endsWith(o.id));
    const margin=Math.round((old?.margin??14)*25.4/72*10)/10;
    const defaults=Object.fromEntries(["odd","even"].flatMap(side=>["left","right","top","bottom"].map(edge=>[side+edge,margin])));
    const inherited=editor.profile||defaults;
    return ["Papier und Ränder für diese Seite",printProfileFields(place?.profile||{...inherited,...place?.paper?{paper:place.paper,width:place.width,height:place.height}:{}}),"Nur für diese Seite übernehmen"];
  }
  if(type==="print-profile"){
    const settings=value==="demo"?s.forms.printDemoProfile:value==="output"?s.forms["output:"+p?.id]?.profile:s.forms.printEdits?.[value]?.profile;
    return ["Papier und Ränder",printProfileFields(settings),"Übernehmen"];
  }
  if(type==="template-edit"){
    const t=s.printTemplates.find(t=>t.id===value);
    return [t?"Druckvorlage bearbeiten":"Druckvorlage anlegen",input("Name","title",t?.name)+select("Anordnung","layout",options(presets),t?.layout||"Gemischt")+
      printProfileFields(t?.profile),"Speichern"];
  }
}
const options=values=>values.map(x=>[x,x]);
function openDialog(kind,value="") {
  const data=modalCopy(kind,value);if(!data)return false;
  modal={kind,value};const [title,body,saveLabel]=data;dialog.setAttribute("aria-label",title);
  dialog.innerHTML=`<form id="modal-form"><header class="dialog-head"><h2>${h(title)}</h2>${tool("Dialog schließen","close","dialog-close")}</header>
    <div class="dialog-body">${body}<p id="form-error" class="warning-box" hidden></p></div><footer class="dialog-foot">${button(saveLabel?"Abbrechen":"Schließen","dialog-close")}
    ${saveLabel?`<button class="btn primary" type="submit">${h(saveLabel)}</button>`:""}</footer></form>`;
  if(!dialog.open)dialog.showModal();
  (dialog.querySelector("input,textarea,select")||dialog.querySelector("button"))?.focus();return true;
}
function formError(message){const node=$("#form-error");node.textContent=message;node.hidden=false;}
function addParticipant(p,m){if(m&&!p.participants.some(person=>person.id===m.id))p.participants.push({id:m.id,name:m.name,voice:m.voice,notation:m.notation,role:""});}

function submit() {
  if(!modal)return;
  const {kind,value}=modal,p=project();
  const v=Object.fromEntries([...dialog.querySelectorAll("[data-key]")].map(el=>[el.dataset.key,el.value]));
  for(const key of ["noScores","includeContents"])v[key]=dialog.querySelector(`[name="${key}"]`)?.checked;
  v.feedbackText=dialog.querySelector("textarea")?.value||"";
  if(scoreSubmit(kind,value,v,context(),formError))return;
  if(["work-edit","new-project","edit-project","member-edit","guest-edit","template-edit"].includes(kind)&&!v.title.trim())return formError("Bitte einen Namen eingeben.");
  if(kind==="reset"){s=demo();registerRegionFixtures(s.drafts);scroll.clear();closeDialog();goto("archiv",true);announce("Demodaten zurückgesetzt.");return;}
  if(kind==="region-new-work"||kind==="review-new-work"){
    const [key,region]=value.split(":"), q=queueItem(key);
    const title=v.title.trim();
    if(!title)return formError("Bitte einen Werktitel eingeben.");
    if(headingWorks(title).length)return formError("Das Werk ist bereits vorhanden. Wähle es aus der Werkliste.");
    const w=addWork(s,{title,composer:"",arranger:"",genre:"Konzertstück",tags:"",duration:"0:00"});
    w.missing=voices.map(voice=>voice.id);
    if(region)changeRegions(q,regionsFor(s,q).map(r=>r.id===region?{...r,work:w.id,checked:false}:r));
    else {q.work=w.id;invalidate(q);}
    announce("Werk angelegt. Die Noten sind noch nicht freigegeben.");
    closeDialog();render();return;
  }
  if(kind==="scan-profile"){
    const name=v.title.trim(), edit=scanDraft(value);
    if(edit.autoPending)return formError("Kantenvorschlag zuerst bestätigen oder verwerfen.");
    if(!name)return formError("Bitte einen Profilnamen eingeben.");
    const profiles=s.scanProfiles||=[];
    const existing=v.profileMode==="update"?profiles.find(p=>p.id===edit.profile):null;
    const profile={id:existing?.id||id(),name,values:scanValues(edit)};
    if(existing)profiles[profiles.indexOf(existing)]=profile;else profiles.push(profile);
    edit.profile=profile.id;edit.profileModified=false;
  } else if(kind==="participant-clear"){
    updateProject(s,p=>{p.participants=[];p.overrides={};});
  } else if(kind==="orchestra-edit"){
    const label=v.title.trim();
    if(!label||orchestraNames(s).includes(label))return formError("Bitte einen neuen Gruppennamen eingeben.");
    (s.orchestras||=[]).push(label);
  } else if(kind==="feedback"){
    if(!v.feedbackText.trim())return formError("Bitte eine Rückmeldung eingeben.");
    s.feedback.push({route:route.join("/"),mode:s.mode,component:v.component,text:v.feedbackText,created:new Date().toISOString()});
  } else if(kind==="work-edit"){
    if(!/^\d{1,3}:[0-5]\d$/.test(v.duration))return formError("Bitte als Minuten:Sekunden eingeben, z. B. 2:30.");
    const w=addWork(s,v,s.works.find(w=>w.id===value));s.archiveId=w.id;
    if(route[2]!=="bearbeiten")s.archiveTab="Stimmen";
  } else if(kind==="booklet-index"){
    const w=s.works.find(w=>w.id===value), number=Math.max(1,Math.min(125,Number(s.forms.bookletNumber)||87)), upper=s.archiveVoice<27;
    const first=Number(v.first),last=Number(v.last);
    if(!v.title.trim()||!Number.isInteger(first)||!Number.isInteger(last)||first<1||last<first||last>(upper?25:26))
      return formError("Titel und gültigen Seitenbereich im Originalheft angeben.");
    w.bookletEntries||={};w.bookletEntries[(upper?"upper":"bass")+":"+number]={title:v.title.trim(),first,last};
    page("arc-"+value).page=first;
  } else if(kind==="archive-add"){
    const target=s.projects.find(p=>p.id===v.project);
    if(!target)return formError("Lege zuerst ein aktives Projekt an.");
    target.positions.push(...value.split(",").map(key=>({id:id(),work:key})));
    target.revision++;s.chosen=[];
    invalidateOutputAcknowledgement(s,target.id);
    closeDialog();s.projectTab="Stückliste";goto("projekte/"+target.id+"/liste");announce("Gemeinsame Stückliste ergänzt.");return;
  } else if(kind==="new-project"||kind==="edit-project"){
    const settings={title:v.title.trim(),type:v.type,emoji:v.emoji,folder:v.folder.split("/").map(x=>x.trim()).filter(Boolean).join("/"),
      noScores:Boolean(v.noScores),includeContents:Boolean(v.includeContents),
      contentsLayout:contentsOptions({paper:v.contentsPaper,orientation:v.contentsOrientation,columns:v.contentsColumns,fontSize:v.contentsFont})};
    if(kind==="new-project"){
      const p={id:id(),...settings,revision:1,positions:[],participants:[],overrides:{},archived:false};
      if(p.type==="Marschbuch")s.forms["output:"+p.id]={layout:"Marschbuch 170 × 120",profile:printProfile({paper:"march"})};
      s.projects.unshift(p);s.forms.replace="";closeDialog();goto("projekte/"+p.id+"/liste");announce("Projekt angelegt.");return;
    }
    updateProject(s,p=>Object.assign(p,settings));
    if(p.noScores&&s.forms["output:"+p.id]?.kind==="Dirigiermappe")selectOutputKind(s,p,"Persönliche Mappe");
    s.forms.outputPreview="";
  }
  else if(kind==="import"){
    s.sessions.unshift({scope:v.scope,result:openCount(s)+" offene Demobelege · "+v.recognition,time:new Date().toLocaleString("de-AT")});
    s.reviewFilter="Offen";
  } else if(["member-edit","guest-edit","participant-edit","matrix-batch"].includes(kind)){
    const voice=Number(v.voice),notation=v.notation;
    if(v.voice===""||!editions(voice).includes(notation))return formError("Bitte eine kompatible Stimme und Notation wählen.");
    if(kind==="member-edit"){
      const old=s.members.find(m=>m.id===value),m={id:old?.id||id(),name:v.title.trim(),voice,notation,ensemble:v.ensemble,alternateVoice:v.alternateVoice===""?null:Number(v.alternateVoice),active:v.active==="true"};
      if(old)s.members[s.members.indexOf(old)]=m;else s.members.unshift(m);
    } else if(kind==="matrix-batch"){
      const keys=s.matrixBatch||[];
      const compatible=keys.every(key=>{
        const [slot,person]=key.split(":");const m=p.participants.find(x=>x.id===person);
        return p.positions.some(x=>x.id===slot&&x.work)&&voices[m?.voice]?.family===voices[voice]?.family;
      });
      if(!compatible)return formError("Die Auswahl enthält inkompatible Instrumentenfamilien. Es wurde keine Zelle geändert.");
      updateProject(s,p=>keys.forEach(key=>{p.overrides[key]={voice,notation};}));s.matrixBatch=[];s.matrixBatchMode=false;
    } else updateProject(s,p=>{
      if(kind==="guest-edit")p.participants.push({id:id(),name:v.title.trim(),voice,notation,role:v.role});
      else Object.assign(p.participants.find(m=>m.id===value),{voice,notation,role:v.role});
    });
  } else if(kind==="print-page-profile"){
    const [key,first,second]=value.split(":");
    updatePlacement(key,first+":"+second,{profile:printProfile(v),a4:false});
  } else if(kind==="print-profile"){
    const profile=printProfile(v);
    if(value==="demo")s.forms.printDemoProfile=profile;
    else if(value==="output"&&p){
      const setup=s.forms["output:"+p.id]||={};
      setup.profile=profile;setup.scaleAck=false;s.forms.outputPreview="";
    } else if(s.forms.printEdits?.[value])s.forms.printEdits[value].profile=profile;
  } else if(kind==="template-edit"){
    const old=s.printTemplates.find(t=>t.id===value);
    const data={id:old?.id||id(),name:v.title.trim(),layout:v.layout,margin:old?.margin??14,profile:printProfile(v)};
    if(old)s.printTemplates[s.printTemplates.indexOf(old)]=data;else s.printTemplates.push(data);
  }
  closeDialog();render();announce(kind==="import"?"Indizierung simuliert. Belege sind in der Prüfliste.":"Lokal gespeichert.");
}
document.addEventListener("submit",event=>{if(event.target.id==="modal-form"){event.preventDefault();submit();}});

function invalidate(q){q.inspected=false;s.checked=s.checked.filter(key=>key!==q.id);}
function reviewReady(q){return q?.work && q.pdf && !fixtures[q.pdf].broken && !fixtures[q.pdf].scoreMixed && !fixtures[q.pdf].combined && q.role!=="Unklar" &&
  (q.role==="Partitur" ? !!q.scoreType : q.voice!=="") && !["Freigegeben","Dublette ignoriert","Fehler","Quelle fehlt","Unterbrochen"].includes(q.status);}
function confirm(items){
  if(!items.length||items.some(q=>!reviewReady(q)||!q.inspected||!inspection(s,q).complete)){announce("Nur gültige, einzeln gesichtete Dokumente können bestätigt werden.");return;}
  for(const q of items){
    const w=s.works.find(w=>w.id===q.work);w.version++;
    const d=draft(q.id), settings=d.appliedScans;
    let pdf=q.pdf;
    if(Object.keys(settings||{}).length){
      pdf="prepared-release-"+id();
      d.wholePublication={key:pdf,pdf:q.pdf,settings:structuredClone(settings)};
    }
    if(q.role==="Partitur"){
      w.scores||=[];w.scores.push({id:id(),label:q.name,type:q.scoreType,pdf,revision:w.version,confirmed:true});
    } else {
      w.missing=w.missing.filter(v=>v!==q.voice);w.approved||={};w.approved[q.voice]={pdf,source:q.name,revision:w.version};
    }
    q.status="Freigegeben";
  }
  registerRegionFixtures(s.drafts);
  s.checked=s.checked.filter(key=>!items.some(q=>q.id===key));
  for(const f of Object.values(s.forms))if(f&&typeof f==="object"&&"ack" in f)f.ack=false;
  announce(items.length+" geprüfte Zuordnung(en) im Demo-Archiv freigegeben.");
}
function changeRegions(q,next){
  const d=draft(q.id);d.undo=[...(d.undo||[]).slice(-11),structuredClone(regionsFor(s,q))];
  d.regions=next;d.regionProposal=null;d.segmentApproved=false;invalidate(q);
}
function regionActions(action,value){
  const [key,regionKey,n]=value.split(":"),q=queueItem(key);if(!q)return;
  const d=draft(key),all=regionsFor(s,q),sequence=notationRegions(all),current=page("review-"+key).page||1;
  const region=all.find(r=>r.id===regionKey);
  if(action==="region-download"){
    const revision=d.regionRevisions?.find(entry=>entry.id===regionKey);
    const asset=revision?.assets.find(entry=>entry.id===n);
    if(asset)download(asset.name,encode(asset.regions.map(r=>regionPage(preparedPage(revision.pdf,r.page,revision.settings),r))));
    return;
  }
  if(action==="region-finish"){
    const revision=d.regionRevisions?.at(-1), check=inspection(s,q);
    if(!d.segmentApproved||!revision?.assets.every(asset=>asset.published))return;
    const covered=new Set(revision.assets.flatMap(asset=>asset.regions.map(r=>r.page)).concat(check.pages));
    if(Array.from({length:check.total},(_,i)=>i+1).some(number=>!covered.has(number)))return;
    q.status="Freigegeben";s.reviewFilter="Alle";s.reviewId=q.id;syncReviewRoute();
    announce("Sammelscan im Demo-Eingang abgeschlossen.");return;
  }
  if(action==="region-publish"){
    const revision=d.regionRevisions?.at(-1), asset=revision?.id===regionKey?revision.assets.find(entry=>entry.id===n):null;
    const work=asset&&s.works.find(entry=>entry.id===asset.work);
    if(!d.segmentApproved||!asset||asset.published||!work)return;
    const pdf="region-"+asset.id;
    asset.published={pdf,revision:++work.version};
    const output={pdf,revision:work.version,source:q.name};
    if(asset.role==="Partitur"){
      (work.scores||=[]).push({...output,id:asset.id,type:asset.edition,label:asset.name,confirmed:true});
    }else{
      (work.publishedParts||={})[asset.edition+":"+asset.notation]=output;
    }
    registerRegionFixtures(s.drafts);

    for(const form of Object.values(s.forms))if(form&&typeof form==="object"&&"ack" in form)form.ack=false;
    announce(asset.material+" im Demo-Archiv freigegeben.");
    return;
  }
  if(q.status==="Freigegeben"&&!["region-select","region-preview"].includes(action))return;
  function replace(next){changeRegions(q,all.map(r=>r.id===regionKey?{...next,checked:false}:r));}
  if(action==="region-select"&&region){
    d.selected=regionKey;d.regionMenu=null;page("review-"+key).page=region.page;
    if(region.purpose==="evidence")d.segmentPreview=false;
    else page("seg-"+key).page=sequence.indexOf(region)+1;
  }
  if(action==="region-recognize"&&region){
    void recognizeRegion(q,region,d);return;
  }
  if(action==="region-accept"&&region&&d.regionProposal?.region===regionKey){
    const proposal=d.regionProposal;
    if(!proposal.textLayer||(!proposal.work&&proposal.voice==null))return;
    const voice=proposal.voice??region.voice;
    replace({...region,work:proposal.work??region.work,voice,
      notation:region.notation===undefined||editions(voice).includes(region.notation)?region.notation:""});
    d.regionProposal=proposal;
    announce("Vorschlag für diese Region übernommen.");
  }
  if(action==="region-draw"){d.drawing=!d.drawing;d.segmentPreview=false;d.regionMenu=null;page("review-"+key).rotation=0;}
  if(action==="region-full"){
    const r={id:id(),page:current,x:0,y:0,w:100,h:100,label:uniqueRegionName(all,"Ganze Seite"),voice:"",work:""};
    changeRegions(q,[...all,r]);d.selected=r.id;d.segmentPreview=false;
  }
  if(action==="region-order"&&region){
    const i=sequence.indexOf(region),other=sequence[i+Number(n)];
    if(i>=0&&other){
      const next=[...all],from=all.indexOf(region),to=all.indexOf(other);
      [next[from],next[to]]=[next[to],next[from]];changeRegions(q,next);
      if(d.segmentPreview)page("seg-"+key).page=i+Number(n)+1;
    }
  }
  if(action==="region-remove"){changeRegions(q,all.filter(r=>r.id!==regionKey));d.selected="";d.regionMenu=null;}
  if(action==="region-undo"&&d.undo?.length){
    d.regions=d.undo.pop().map(r=>({...r,checked:false}));d.selected="";d.segmentPreview=false;
    d.segmentApproved=false;d.regionProposal=null;invalidate(q);
  }
  if(action==="region-preview"){
    if(d.segmentPreview){
      const item=sequence[(page("seg-"+key).page||1)-1];
      if(item){d.selected=item.id;page("review-"+key).page=item.page;}
    } else {
      const i=sequence.findIndex(r=>r.id===d.selected&&r.page===current);
      const first=sequence.findIndex(r=>r.page===current);
      page("seg-"+key).page=Math.max(0,i>=0?i:first)+1;
    }
    d.segmentPreview=!d.segmentPreview;d.drawing=false;d.regionMenu=null;
    if(["review-"+key,"seg-"+key].includes(s.expanded))s.expanded=(d.segmentPreview?"seg-":"review-")+key;
  }
  if(action==="region-check"&&region&&d.segmentPreview&&region.purpose!=="evidence"&&!regionBlockers(region,all,q).length){
    const viewer=workspace.querySelector('[data-viewer="seg-'+key+'"]');
    const actual=Math.min(page("seg-"+key).page||1,sequence.length);
    if(sequence[actual-1]!==region||!viewer?.querySelector(".paper-frame.ready"))return;
    d.regions=all.map(r=>r.id===regionKey?{...r,checked:!r.checked}:r);d.segmentApproved=false;
  }
  if(action==="region-save"&&d.segmentPreview&&!(d.segmentApproved&&d.regionRevisions?.at(-1)?.assets.every(asset=>asset.work))&&sequence.length&&
      sequence.every(r=>r.checked&&!regionBlockers(r,all,q).length)){
    const assets=new Map();
    for(const r of sequence){
      const work=r.work||q.work, role=r.role||"Einzelstimme", edition=role==="Partitur"?r.scoreType:r.voice;
      const notation=role==="Einzelstimme"?r.notation??editions(edition)[0]:undefined;
      const group=JSON.stringify([work,role,edition,notation]);
      if(!assets.has(group)){
        const title=s.works.find(w=>w.id===work)?.title||"Werk";
        const material=role==="Partitur"?edition:voices[edition]?.name||"Einzelstimme";
        const name=(title+" - "+material).replace(/[<>:"/\\|?*]/g,"_")+".pdf";
        assets.set(group,{id:id(),work,role,edition,notation,title,material,name,regions:[]});
      }
      assets.get(group).regions.push(structuredClone(r));
    }
    const revision={id:id(),pdf:q.pdf,settings:structuredClone(d.appliedScans||{}),assets:[...assets.values()]};
    (d.regionRevisions||=[]).push(revision);
    d.segmentApproved=true;announce(revision.assets.length+" PDF-Ausgabe(n) als lokale Demo-Revision gespeichert.");
  }
  if(action==="region-geometry"&&region){
    d.geometryRegion=d.geometryRegion===regionKey?null:regionKey;d.regionMenu=null;
  }
  if(action==="region-rotate"&&region){
    replace({...region,rotation:((region.rotation||0)+Number(n)+360)%360});
    d.regionMenu=null;announce("Drehung gilt für den Notenausschnitt in der Folge.");
  }
  if(action==="region-reset-geometry"&&region){
    replace({...region,points:null,rotation:0});d.regionMenu=null;d.geometryRegion=null;
  }
}
const movementNumbers=["i","ii","iii","iv","v","vi","vii","viii","ix","x"];
function canonicalHeading(value){
  return normalized(value.toLowerCase().replace(/oe/g,"ö").replace(/ae/g,"ä").replace(/ue/g,"ü"))
    .replace(/[·–—-]+/g," ").replace(/\s+/g," ").trim().replace(/\bsatz ([ivx]+)\b/g,(term,number)=>{
      const index=movementNumbers.indexOf(number);return index<0?term:"satz "+(index+1);
    });
}
function headingWorks(title){
  const key=canonicalHeading(title);
  const matches=s.works.filter(work=>canonicalHeading(work.title)===key);
  if(matches.length||!key.endsWith(" satz 1"))return matches;
  return s.works.filter(work=>canonicalHeading(work.title)===key.slice(0,-7));
}
async function recognizeRegion(q,region,d){
  const settings=d.appliedScans?.[region.page], frame=regionPoints(region), sourceKey=q.pdf;
  try{
    const page=preparedPage(sourceKey,region.page,d.appliedScans);
    const lines=await pageRegionText(encode([page]),frame);
    const current=regionsFor(s,q).find(r=>r.id===region.id);
    if(q.pdf!==sourceKey||d.appliedScans?.[region.page]!==settings||!current||current.role!==region.role||
      JSON.stringify(regionPoints(current))!==JSON.stringify(frame))return;
    const headings=lines.filter(line=>line.top<=30&&line.height>=15&&/\p{L}{3}/u.test(line.text));
    const maxHeight=Math.max(0,...headings.map(line=>line.height));
    const titles=[...new Set(headings.filter(line=>line.height>=.9*maxHeight).map(({text})=>
      text.replace(/\s+[-·]\s+(.+)$/,(suffix,tail)=>{
        const key=canonicalHeading(tail);
        return key==="partitur"||voices.some(v=>canonicalHeading(v.name)===key)?"":suffix;
      })))];
    const title=titles.length===1?titles[0]:"", matches=title?headingWorks(title):[];
    const parts=region.role==="Partitur"?[]:voices.filter(v=>lines.some(line=>
      canonicalHeading(line.text).startsWith(canonicalHeading(v.name)+" in ")));
    d.regionProposal={region:region.id,title:matches.length===1?matches[0].title:title,work:matches.length===1?matches[0].id:null,
      newTitle:title&&!matches.length?title:null,ambiguous:matches.length>1,voice:parts.length===1?parts[0].id:null,prepared:Boolean(settings),textLayer:true};
    render();
  }catch{announce("Die Textschicht dieses Ausschnitts ließ sich nicht auswerten. Zuordnung bitte manuell prüfen.");}
}
function pdfAction(action,value){
  const [key,n]=value.split(":"),v=page(key),total=v.numPages||totals.get(key)||1;
  if(["pdf-step","pdf-page"].includes(action)&&s.forms.printEdits?.[key])s.forms.printEdits[key].follow=false;
  if(action==="pdf-step")v.page=Math.max(1,Math.min(total,(v.page||1)+Number(n)));
  if(action==="pdf-page")v.page=Math.max(1,Math.min(total,Number(n)));
  if(action==="pdf-rotate")v.rotation=((v.rotation||0)+90)%360;
  if(action==="pdf-thumbs")v.thumbs=!v.thumbs;
  if(action==="pdf-expand")s.expanded=s.expanded===key?"":key;
  if(action==="pdf-text")v.textSearch=!v.textSearch;
}
function scanDraft(key){
  const original=draft(key);
  const pages=original.scanPages||={};
  return pages[page("review-"+key).page||1]||={...scanValues(original),profile:original.profile||""};
}
function scanEdgeAt(context,position,vertical,reverse){
  const {width,height}=context.canvas;
  const length=vertical?height:width, across=vertical?width:height;
  const fixed=Math.min(across-1,Math.round(across*position));
  const size=Math.max(2,Math.round(length*.15));
  const pixels=vertical?context.getImageData(fixed,reverse?height-size:0,1,size).data:
    context.getImageData(reverse?width-size:0,fixed,size,1).data;
  const light=i=>.2126*pixels[i*4]+.7152*pixels[i*4+1]+.0722*pixels[i*4+2];
  const stride=Math.max(1,Math.round(length*.006));
  let best={score:35,margin:0};
  const direction=reverse?-1:1;
  for(let i=2*stride;i<size-2*stride;i++){
    const inside=Math.min(light(i+direction*stride),light(i+direction*2*stride));
    const outside=Math.max(light(i-direction*stride),light(i-direction*2*stride));
    const score=inside-outside;
    if(inside>=180&&score>best.score)best={score,margin:(reverse?size-1-i:i)*100/length};
  }
  return best.margin;
}
async function proposeScan(key){
  const q=queueItem(key), number=page("review-"+key).page||1;
  let canvas;
  try{canvas=await sourceCanvas(q.pdf,number);}
  catch{announce("Die Originalseite konnte nicht für die Kantensuche gelesen werden.");return;}
  if(currentQ()?.id!==key||(page("review-"+key).page||1)!==number)return;
  const edit=scanDraft(key);
  const ctx=canvas.getContext("2d");
  const edge=(pos,vertical,reverse)=>scanEdgeAt(ctx,pos,vertical,reverse);
  function estimate(vertical,reverse){
    const hits=Array.from({length:9},(_,i)=>edge(.18+i*.08,vertical,reverse));
    if(!hits[0]||!hits[8])return null;
    const slope=(hits[8]-hits[0])/.64;
    const start=hits[0]-.18*slope;
    if(Math.abs(slope)>10||hits.filter((hit,i)=>hit&&Math.abs(hit-start-(.18+i*.08)*slope)<.9).length<7)return null;
    return at=>clampNumber(Math.round((start+slope*at)*10)/10,0,18);
  }
  const [left,right,top,bottom]=[[false,false],[false,true],[true,false],[true,true]].map(([v,r])=>estimate(v,r));
  if(![left,right,top,bottom].some(Boolean)){
    edit.autoMessage="Keine eindeutige Papierkante gefunden. Der bisherige Rahmen bleibt bestehen.";
    render();return;
  }
  edit.autoBefore||={...scanValues(edit),profile:edit.profile,derivative:edit.derivative};
  const prior=scanValues(edit).corners;
  const guessed=[
    [left?.(0)??prior[0][0],top?.(0)??prior[0][1]],
    [right?100-right(0):prior[1][0],top?.(1)??prior[1][1]],
    [right?100-right(1):prior[2][0],bottom?100-bottom(1):prior[2][1]],
    [left?.(1)??prior[3][0],bottom?100-bottom(0):prior[3][1]]
  ];
  if(!validRegionPoints(guessed)){edit.autoMessage="Papierrahmen prüfen und Ecken manuell ausrichten.";render();return;}
  const count=[left,right,top,bottom].filter(Boolean).length;
  Object.assign(edit,{corners:guessed,showEdges:true,autoPending:true,profile:"",derivative:null,
    autoMessage:count+" von 4 Papierkanten in der Vorschau geschätzt. Prüfe alle Ecken und bestätige den Rahmen."});
  if(draft(key).scanMode==="after")draft(key).scanMode="compare";
  render();
}
async function proposeReview(q){
  if(!q||!q.pdf||!["Neue Datei","Konflikt","Unklar","Dublette","Zurückgestellt"].includes(q.status))return;
  const fixture=fixtures[q.pdf], before=[q.work,q.role,q.voice,q.status];
  try{
    const lines=await sourceText(q.pdf);
    if(queueItem(q.id)!==q||before.some((value,i)=>value!==[q.work,q.role,q.voice,q.status][i]))return;
    const canonical=value=>normalized(String(value).replace(/oe/g,"ö").replace(/ae/g,"ä").replace(/ue/g,"ü"));
    const heading=lines.slice(0,8).map(canonical);
    const title=fixture.title&&heading.includes(canonical(fixture.title))?fixture.title:"";
    const work=title&&s.works.find(w=>canonical(w.title)===canonical(title));
    const voice=voices.find(v=>heading.some(line=>line===canonical(v.name)||line.startsWith(canonical(v.name)+" in ")));
    const partLabel=lines.find(line=>/ in (C|B|Es|F)$/.test(line));
    const score=Boolean(fixture.score)||q.role==="Partitur";
    if(title&&!fixture.scoreMixed)q.work=work?.id||"";
    if(!fixture.scoreMixed){
      if(score)q.role="Partitur";
      else if(partLabel){
        q.role="Einzelstimme";
        if(voice)q.voice=voice.id;
        else if(!voices[q.voice]||!canonical(partLabel).startsWith(canonical(voices[q.voice].family)+" "))q.voice="";
      }
    }
    draft(q.id).reviewProposal={title,partLabel,voice:voice?.id,matched:Boolean(work),mixed:Boolean(fixture.scoreMixed)};
    invalidate(q);render();
    announce("Vorschläge im Entwurf. Prüfe Werk, Dokumentrolle und Stimme.");
  }catch{announce("Die Demo-Textschicht konnte nicht gelesen werden. Die Zuordnung lässt sich manuell bearbeiten.");}
}
function projectAction(action,value) {
  const p=project(),f=s.forms;
  if(!p)return false;
  if(action==="project-tab"){goto("projekte/"+p.id+"/"+["liste","personen","matrix","ausgabe","partituren"][projectTabs.indexOf(value)]);return "navigation";}
  if(action==="project-archive"){updateProject(s,p=>p.archived=!p.archived);closeDialog();}
  else if(action==="project-duplicate"){
    const copy=structuredClone(p);copy.id=id();copy.title+=" · Kopie";copy.revision=1;copy.archived=false;copy.overrides={};copy.scoreOverrides={};
    for(const slot of copy.positions){
      const old=slot.id;slot.id=id();
      if(p.scoreOverrides?.[old])copy.scoreOverrides[slot.id]=p.scoreOverrides[old];
      for(const m of copy.participants)if(p.overrides[old+":"+m.id])copy.overrides[slot.id+":"+m.id]=p.overrides[old+":"+m.id];
    }
    s.projects.unshift(copy);closeDialog();goto("projekte/"+copy.id+"/liste");return "navigation";
  } else if(action==="project-contents"){
    updateProject(s,p=>p.includeContents=p.includeContents===false);f.outputPreview="";
  } else if(action==="slot-replace")f.replace=f.replace===value?"":value;
  else if(action==="slot-reserve")updateProject(s,p=>p.positions.push({id:id(),work:null}));
  else if(action==="slot-add"){
    updateProject(s,p=>{
      const old=p.positions.find(slot=>slot.id===f.replace);
      if(old){old.work=value;Object.keys(p.overrides).filter(key=>key.startsWith(old.id+":")).forEach(key=>delete p.overrides[key]);}
      else p.positions.push({id:id(),work:value});
    });
    announce(f.replace?"Werk an derselben Position ersetzt. Die zugehörigen Ausgabewahlen werden neu geprüft.":"Werk zur gemeinsamen Liste hinzugefügt.");f.replace="";
  } else if(action==="slot-move"){
    const [key,n]=value.split(":"),i=p.positions.findIndex(slot=>slot.id===key),j=i+Number(n);
    if(i>=0&&j>=0&&j<p.positions.length)updateProject(s,p=>{[p.positions[i],p.positions[j]]=[p.positions[j],p.positions[i]];});
  } else if(action==="slot-remove")
    updateProject(s,p=>{p.positions=p.positions.filter(slot=>slot.id!==value);Object.keys(p.overrides).filter(key=>key.startsWith(value+":")).forEach(key=>delete p.overrides[key]);if(p.scoreOverrides)delete p.scoreOverrides[value];});
  else if(action==="participant-add")updateProject(s,p=>addParticipant(p,s.members.find(m=>m.id===value)));
  else if(["participant-all","participant-selected","participant-select-all","participant-select"].includes(action)){
    const key="selectedMembers:"+p.id, selected=f[key]||[], available=availableParticipants(s,p);
    if(action==="participant-select")f[key]=toggle(selected,value);
    if(action==="participant-select-all")f[key]=available.every(m=>selected.includes(m.id))?[]:available.map(m=>m.id);
    if(action==="participant-all"||action==="participant-selected"){
      updateProject(s,p=>available.filter(m=>action==="participant-all"||selected.includes(m.id)).forEach(m=>addParticipant(p,m)));
      f[key]=[];
    }
  }
  else if(action==="participant-remove")
    updateProject(s,p=>{p.participants=p.participants.filter(m=>m.id!==value);Object.keys(p.overrides).filter(key=>key.endsWith(":"+value)).forEach(key=>delete p.overrides[key]);});
  else if(action==="matrix-missing"){s.matrixMissing=!s.matrixMissing;s.matrixPinned="";s.matrixPage=0;}
  else if(action==="matrix-page")s.matrixPage=Math.max(0,s.matrixPage+Number(value));
  else if(action==="matrix-col"){s.matrixCol=Math.max(0,s.matrixCol+Number(value));s.matrixPerson="";}
  else if(action==="matrix-cell-jump")openMatrixCell(p,value);
  else if(action==="preflight-all")f["all-preflight:"+p.id]=!f["all-preflight:"+p.id];
  else if(action==="preflight-cell"){
    goto("projekte/"+p.id+"/matrix?preflight=1&cell="+encodeURIComponent(value));return "navigation";
  }
  else if(action==="matrix-cell"){if(s.matrixBatchMode)s.matrixBatch=toggle(s.matrixBatch||[],value);else s.matrixCell=value;}
  else if(action==="matrix-multiselect"){s.matrixBatchMode=!s.matrixBatchMode;if(!s.matrixBatchMode)s.matrixBatch=[];}
  else if(action==="matrix-save"){
    const d=f["cell:"+s.matrixCell],m=p.participants.find(m=>m.id===s.matrixCell?.split(":")[1]);
    if(d&&m&&editions(Number(d.voice)).includes(d.notation)&&voices[d.voice]?.family===voices[m.voice]?.family){
      updateProject(s,p=>{p.overrides[s.matrixCell]={voice:Number(d.voice),notation:d.notation};});delete f["cell:"+s.matrixCell];announce("Persönliche Positionswahl gespeichert.");
    }
  } else if(action==="matrix-inherit"){updateProject(s,p=>delete p.overrides[s.matrixCell]);delete f["cell:"+s.matrixCell];}
  else if(action==="matrix-recover"){
    const [slotId,personId]=s.matrixCell.split(":");
    const slot=p.positions.find(entry=>entry.id===slotId), member=p.participants.find(entry=>entry.id===personId);
    if(!slot||!member)return true;
    const target="projekte/"+p.id+"/matrix?cell="+encodeURIComponent(s.matrixCell);
    const v=resolve(p,slot,member,s.works);
    const context={target,work:slot.work,label:v.work.title+" · "+member.name+" · "+voices[v.voice].name+" · "+v.notation};
    if(value.startsWith("q")){s.reviewReturn=target;f.reviewMatrixContext={...context,queue:value};goto("eingang/"+value+"?filter=Alle");}
    else {
      f.archiveMatrixContext=context;s.archiveTab="Stimmen";s.archiveVoice=v.voice;
      s.tabs["notation:"+slot.work]=v.notation;goto("archiv/"+slot.work);
    }
    return "navigation";
  } else if(action==="to-missing"){s.matrixMissing=true;goto("projekte/"+p.id+"/matrix?preflight=1&missing=1");return "navigation";}
  else if(action==="output-create"){
    const all=f["output:"+p.id]?.kind==="Alle Teilnehmenden";
    const outputs=all?p.participants.map(member=>makeOutput(s,p,member.id)):[makeOutput(s,p)];
    if(outputs.length&&outputs.every(Boolean)){
      if(all){
        const safe=name=>name.replace(/[<>:"/\\|?*\x00-\x1f]/g,"_").slice(0,100);
        const files=outputs.map((entry,i)=>({name:(i+1)+" - "+safe(entry.person)+".pdf",bytes:encode(outputPages(entry))}));
        download(safe(p.title)+".zip",zipFiles(files),"application/zip");
      }
      s.exports.unshift(...outputs);f.outputPreview=outputs[0].id;
      announce(all?outputs.length+" Demo-PDFs im Projekt-ZIP und im Exportverlauf.":"Demo-PDF erzeugt und mit festem Stand im Exportverlauf gespeichert.");
      requestAnimationFrame(()=>workspace.querySelector(".print-review")?.scrollIntoView({block:"start"}));
    }
    else announce("Prüfe Auswahl, fehlende Noten sowie Papierformat und Ränder vor dem Export.");
  } else if(["output-slot","output-cover","output-ack","output-duplex"].includes(action)){
    const d=f["output:"+p.id]||={};
    if(action==="output-slot"){d.slots=toggle(d.slots||[],value);d.ack=false;}
    if(action==="output-cover")d.cover=!d.cover;
    if(action==="output-duplex")d.duplex=!d.duplex;
    if(action==="output-ack")d.ack=!d.ack;
    f.outputPreview="";
  } else return false;
  return true;
}

function act(action,value,el) {
  if(action==="contents-settings"){
    openDialog("edit-project",value);dialog.querySelector('[data-key="contentsPaper"]')?.focus();return;
  }
  if(openDialog(action,value))return;
  const f=s.forms,q=queueItem(value);
  if(scoreAction(action,value,context(),el))return;
  if(action.startsWith("review-tab:")){
    const key=action.split(":")[1];
    if(["review-","seg-","scan-"].some(prefix=>s.expanded===prefix+key)){
      s.expanded=(value==="Scanaufbereitung"?"scan-":value==="Regionen"&&draft(key).segmentPreview?"seg-":"review-")+key;
    }
    s.tabs["review:"+key]=value;if(value==="Regionen")page("review-"+key).rotation=0;
    render();return;
  }
  if(action.startsWith("region-")){regionActions(action,value);render();return;}
  if(action.startsWith("pdf-")){pdfAction(action,value);render();return;}
  const handled=projectAction(action,value);
  if(handled){if(handled!=="navigation")render();return;}
  switch(action){
    case "dialog-close":closeDialog();return;
    case "collapse-rail":s.collapsed=!s.collapsed;break;
    case "global-search":goto("archiv");setTimeout(()=>workspace.querySelector('[data-key="query"]')?.focus(),70);return;
    case "notifications":goto("eingang?filter=Probleme");return;
    case "feedback-export":download("notenarchiv-rueckmeldungen.json",JSON.stringify(s.feedback,null,2),"application/json");return;
    case "archive-work":s.archiveId=value;s.archiveTab="Stimmen";goto("archiv/"+value);return;
    case "matrix-voice":s.archiveVoice=Number(value);s.archiveTab="Stimmen";break;
    case "archive-tab":s.archiveTab=value;break;
    case "work-score-toggle":{
      const w=s.works.find(w=>w.id===value);
      if(!w)return;
      w.noScore=!w.noScore;
      for(const p of s.projects.filter(p=>p.positions.some(slot=>slot.work===w.id))){
        p.revision++;
        invalidateOutputAcknowledgement(s,p.id);
      }
      break;
    }
    case "workflow-step":f.workflowStep=Math.max(0,Number(value));break;
    case "workflow-done":{
      const [project,step]=value.split(":");
      const done=f.workflowDone||={};
      done[project]=toggle(done[project]||[],step);
      break;
    }
    case "archive-options":s.filter.options=!s.filter.options;break;
    case "piece-filters":f.pieceFilterOpen=!f.pieceFilterOpen;break;
    case "archive-all-filters":s.filter.allFilters=!s.filter.allFilters;break;
    case "grid-sort":{
      const [table,column]=value.split(":");
      const grids=f.tables||={}, prefs=grids[table]||={};
      prefs.sort=cycleSort(prefs.sort,column);break;
    }
    case "archive-sort":{
      const sort=archiveSort(s);
      s.filter.sort=sort.key!==value?value+":asc":sort.direction==="asc"?value+":desc":"";
      break;
    }
    case "archive-movements":{
      const entry=archiveGroups(s).find(group=>group.work.id===value);
      if(entry?.toggle)(s.filter.expandedWorks||={})[value]=!entry.expanded;
      break;
    }
    case "archive-all":{
      const ids=archiveGroups(s).filter(entry=>entry.matched).map(entry=>entry.work.id);
      s.chosen=el.checked?[...new Set([...s.chosen,...ids])]:s.chosen.filter(id=>!ids.includes(id));break;
    }
    case "archive-check":s.chosen=toggle(s.chosen,value);break;
    case "filter-reset":Object.assign(s.filter,Object.fromEntries(["query",...archiveFacets].map(key=>[key,""])));break;
    case "toggle-preview":s.showPdf=!s.showPdf;break;
    case "prefer-edition":{
      const w=s.works.find(w=>w.id===value);w.preferred||={};w.preferred[s.archiveVoice]=s.tabs["notation:"+w.id]||editions(s.archiveVoice)[0];
      announce("Ausgabe als Archivpräferenz gespeichert.");break;
    }
    case "booklet-go":{
      const number=Math.max(1,Math.min(125,Number(f.bookletNumber)||87));
      const w=s.works.find(w=>w.id===value);
      const entry=w?.bookletEntries?.[(s.archiveVoice>=27?"bass":"upper")+":"+number];
      page("arc-"+value).page=entry?.first||(s.archiveVoice>=27?Math.ceil((number-1)/5)+1:Math.ceil(number/5));
      announce("Fundstelle für Stück "+number+" aufgerufen.");break;
    }
    case "download-fixture":{if(isRegionFixture(value)){download(value+".pdf",fixturePdf(value));return;}const a=document.createElement("a");a.href="/media/"+value+".pdf";a.download=value+".pdf";a.click();return;}
    case "download-generated":if(generated[value]&&generated[value].downloadable!==false)download(value+".pdf",generated[value].bytes);return;
    case "review-filter":s.reviewFilter=value;syncReviewRoute();break;
    case "review-open":s.reviewId=value;syncReviewRoute();break;
    case "queue-step":{
      const list=filteredQueue(s),next=list[list.findIndex(q=>q.id===currentQ()?.id)+Number(value)];
      if(next){s.reviewId=next.id;syncReviewRoute();}break;
    }
    case "review-auto":void proposeReview(q);return;
    case "review-skip-duplicate":{
      if(q?.status!=="Dublette"||!s.queue.some(item=>item!==q&&item.pdf===q.pdf&&item.status!=="Dublette ignoriert"))return;
      q.status="Dublette ignoriert";invalidate(q);syncReviewRoute();announce("Identische Zweitdatei ausgeblendet. Die PDF bleibt im Eingang unter „Alle Dokumente“ sichtbar.");break;
    }
    case "review-restore-duplicate":if(q?.status==="Dublette ignoriert"){q.status="Dublette";invalidate(q);}break;
    case "review-evidence":draft(value).evidence=!draft(value).evidence;break;
    case "review-check":s.checked=toggle(s.checked,value);break;
    case "inspect-page":{
      const viewer=workspace.querySelector('[data-viewer="review-'+value+'"] .paper-frame.ready');
      const number=page("review-"+value).page||1;
      if(!q||q.status==="Freigegeben")return;
      if(!viewer){announce("Warte auf die gerenderte Seite und prüfe sie, bevor du sie markierst.");return;}
      const check=inspection(s,q);
      if(number<1||number>check.total)return;
      const pages=check.pages.includes(number)?check.pages.filter(n=>n!==number):[...check.pages,number];
      draft(value).inspection={revision:check.revision,pages};invalidate(q);
      break;
    }
    case "inspect":
      if(reviewReady(q)&&inspection(s,q).complete){q.inspected=true;announce("Sichtprüfung festgehalten. Die Zuordnung kann jetzt bestätigt werden.");}break;
    case "confirm-one":if(q)confirm([q]);break;
    case "batch-confirm":confirm(s.queue.filter(q=>s.checked.includes(q.id)));break;
    case "defer":if(q){q.status="Zurückgestellt";invalidate(q);announce("Dokument zurückgestellt. Es bleibt in der Prüfliste.");}break;
    case "recover":
      if(q){if(q.status!=="Unterbrochen")q.pdf="crop";q.status="Neue Datei";q.evidence="Neue Demo-Quelle bereitgestellt. Sichtprüfung und Zuordnung sind erneut erforderlich.";q.reviewRevision=(q.reviewRevision||0)+1;invalidate(q);announce("Wiederaufnahme simuliert. Die Quelle wartet auf Sichtprüfung.");}break;
    case "scan-tones":{
      const [key,preset]=value.split(":");
      const edit=scanDraft(key);
      if(edit.toneMode!=="photo"&&tonePresets[preset])Object.assign(edit,tonePresets[preset],{derivative:null,profileModified:Boolean(edit.profile)});
      break;
    }
    case "scan-edges":{const edit=scanDraft(value);edit.showEdges=edit.showEdges===false;break;}
    case "scan-mode":{
      const [key,mode]=value.split(":");draft(key).scanMode=mode;break;
    }
    case "scan-page":{
      const [key,step]=value.split(":"),v=page("review-"+key);
      v.page=clampNumber((v.page||1)+Number(step),1,fixtures[queueItem(key).pdf].pages);break;
    }
    case "scan-reset-frame":{
      const edit=scanDraft(value);
      Object.assign(edit,{corners:scanValues({}).corners,derivative:null,autoPending:false,autoBefore:null,autoMessage:null});break;
    }
    case "scan-auto":void proposeScan(value);return;
    case "scan-auto-confirm":{const edit=scanDraft(value);edit.autoPending=false;edit.autoBefore=null;edit.autoMessage=null;break;}
    case "scan-auto-discard":{
      const edit=scanDraft(value);
      Object.assign(edit,edit.autoBefore,{autoPending:false,autoBefore:null,autoMessage:null});break;
    }
    case "derivative-create":{
      const d=scanDraft(value);
      if(d.autoPending)return;
      const record={id:id(),source:value,page:page("review-"+value).page||1,approved:false,settings:scanValues(d)};
      let reset=0;
      s.derivatives.push(record);d.derivative=record.id;
      const documentDraft=draft(value), scans=documentDraft.appliedScans||={};
      if(JSON.stringify(scans[record.page])!==JSON.stringify(record.settings)){
        scans[record.page]=record.settings;
        const item=queueItem(value);
        reset=notationRegions(regionsFor(s,item)).filter(r=>r.page===record.page&&r.checked).length;
        documentDraft.regions=regionsFor(s,item).map(r=>r.page===record.page?{...r,checked:false}:r);
        documentDraft.undo=[];documentDraft.regionProposal=null;documentDraft.segmentApproved=false;item.reviewRevision=(item.reviewRevision||0)+1;invalidate(item);
        documentDraft.segmentPreview=false;
      }
      announce(reset?reset+" Ausschnitt(e) auf dieser Seite erneut prüfen. Gespeicherte PDFs bleiben verfügbar.":"Bearbeitete Seite gespeichert und für die Regionen übernommen.");break;
    }
    case "derivative-approve":{
      const d=s.derivatives.find(d=>d.id===value);if(d)d.approved=true;announce("Scanbearbeitung visuell freigegeben.");break;
    }
    case "print-edit-open":{
      const output=s.exports.find(o=>value.endsWith(o.id));
      const profile=value==="print-demo"?f.printDemoProfile:output?.profile;
      (f.printEdits||={})[value]={placements:structuredClone(output?.placements||{}),profile:structuredClone(profile),follow:false};
      break;
    }
    case "print-select":
    case "print-reset":{
      const [key,first,second]=value.split(":"),editor=f.printEdits?.[key],logical=first+":"+second;
      if(!editor)return;
      if(action==="print-reset")delete editor.placements[logical];
      editor.logical=logical;editor.follow=action==="print-reset";
      break;
    }
    case "print-edit-close":delete f.printEdits[value];break;
    case "print-edit-save":{
      const old=s.exports.find(o=>value.endsWith(o.id)), edit=f.printEdits?.[value];
      if(!old||!edit)return;
      const next={...structuredClone(old),id:id(),placements:structuredClone(edit.placements),profile:structuredClone(edit.profile),parentOutput:old.id,created:new Date().toISOString()};
      if(outputPages(next).some(sheet=>sheet.invalid)){announce("Papierformat oder Sperrbereiche korrigieren, bevor die Ausgabe gespeichert wird.");return;}
      s.exports.unshift(next);
      const nextKey=value.startsWith("current-")?"current-"+next.id:"history-"+next.id;
      page(nextKey).page=page(value).page||1;
      if(value.startsWith("current-"))f.outputPreview=next.id;
      else {f.historyId=next.id;f.historyMode="complete";f.historySlot="";f.historySheet="";}
      delete f.printEdits[value];
      announce("Neue Ausgabe gespeichert. Der vorherige PDF-Stand bleibt im Verlauf.");
      break;
    }
    case "print-to-scan":
      f.printReturn={route:location.hash.slice(1),queue:value};
      s.reviewReturn=null;s.tabs["review:"+value]="Scanaufbereitung";goto("eingang/"+value+"?filter=Alle");return;
    case "print-to-work":
      f.printReturn={route:location.hash.slice(1),work:value};goto("archiv/"+value+"/bearbeiten");return;
    case "print-return":{
      const target=f.printReturn?.route||"ausgaben";
      delete f.printReturn;goto(target);return;
    }
    case "history-open":f.historyId=value;f.historyMode="complete";f.historySlot="";f.historySheet="";f.historyReplacement="";break;
    case "settings-tab":goto("einstellungen/"+encodeURIComponent(value));return;
    default:return;
  }
  render();
}
document.addEventListener("click",event=>{
  if(event.target.closest(".skip")){event.preventDefault();workspace.focus();return;}
  const el=event.target.closest("[data-act]");if(el&&!el.disabled)act(el.dataset.act,el.dataset.value||"",el);
});

function syncReviewRoute(){
  const item=currentQ();
  const url="eingang"+(item?"/"+item.id:"")+"?filter="+encodeURIComponent(s.reviewFilter);
  if(item)s.reviewId=item.id;
  history.replaceState(null,"","#"+url);
  baseHash=location.hash;
  route=["eingang",item?.id].filter(Boolean);
}
function setField(key,value) {
  if(key.startsWith("scanExact:"))key=key.slice("scanExact:".length);
  const [name,a,b,c]=key.split(":");
  if(scoreField(key,value,context(),invalidate,changeRegions))return;
  if(name==="printPlacement"||name==="printExact"){
    const editor=s.forms.printEdits?.[a], logical=b+":"+c;
    if(editor){
      const setting=key.split(":").at(-1);
      const ranges={scale:[25,300],rotation:[-180,180],anchorX:[0,100],anchorY:[0,100],width:[60,650],height:[60,650]};
      if(setting!=="paper"&&(!value||!ranges[setting]||!Number.isFinite(Number(value))))return;
      const next=setting==="paper"?value:clampNumber(Number(value),...ranges[setting]);
      const profile=editor.placements[logical]?.profile;
      const paperSetting=["paper","width","height"].includes(setting);
      updatePlacement(a,logical,profile&&paperSetting?{profile:printProfile({...profile,[setting]:next})}:
        {[setting]:next,...setting==="scale"?{sizeBasis:"native"}:{}});
      if(setting==="paper")delete editor.placements[logical].a4;
    }
    return;
  }
  if(name==="gridSearch"||name==="gridFacet"){
    const tables=s.forms.tables||={}, prefs=tables[a]||={};
    if(name==="gridSearch")prefs.query=value;
    else (prefs.facets||={})[b]=value;
    return;
  }
  if(name==="zoom"){page(a).zoom=value;return;}
  if(name==="sheetPage"){page(a).page=clampNumber(Math.round(Number(value)||1),1,page(a).numPages||totals.get(a)||1);if(s.forms.printEdits?.[a])s.forms.printEdits[a].follow=false;return;}
  if(name==="pdfQuery"){page(a).query=value;return;}
  if(key.startsWith("pieceFacet:")){(s.forms.pieceFacets||={})[a]=value;return;}
  if(["query","sort",...archiveFacets].includes(key)){s.filter[key]=value;return;}
  if(key==="mode"){
    const current=(s.matrixCol||0)*matrixColumnSize(s);
    s.mode=value;s.matrixCol=Math.floor(current/matrixColumnSize(s));
    if(s.matrixPerson){
      const index=project()?.participants.findIndex(member=>member.id===s.matrixPerson)??-1;
      if(index>=0)s.matrixCol=Math.floor(index/matrixColumnSize(s));
    }
    return;
  }
  if(key==="matrixQuery"){s.matrixQuery=value;s.matrixPinned="";s.matrixPage=0;return;}
  if(key==="matrixPerson"){
    const index=project()?.participants.findIndex(member=>member.id===value)??-1;
    if(index>=0)s.matrixCol=Math.floor(index/matrixColumnSize(s));
    s.matrixPerson=value;return;
  }
  if(key==="archiveVoice"){
    if(value!=="")s.archiveVoice=Number(value);
    const notationKey="notation:"+s.archiveId;
    if(!editions(s.archiveVoice).includes(s.tabs[notationKey]))delete s.tabs[notationKey];
    page("arc-"+s.archiveId).page=1;
    return;
  }
  if(key==="archiveNotation"){s.tabs["notation:"+s.archiveId]=value;return;}
  if(name==="reviewVoice"||name==="reviewWork"){
    const q=queueItem(a);
    if(q.status!=="Freigegeben"){q[name==="reviewVoice"?"voice":"work"]=name==="reviewVoice"&&value!==""?Number(value):value;invalidate(q);}return;
  }
  if(["region","regionVoice","regionNotation","regionWork","regionName","regionPurpose"].includes(name)){
    const q=queueItem(a);if(q.status==="Freigegeben")return;
    const next=regionsFor(s,q).map(r=>({...r})),r=next.find(r=>r.id===b);
    if(!r)return;
    if(name==="regionName"){
      const label=value.trim().slice(0,100), key=regionNameKey(label);
      if(r.label===label)return;
      if(!key||next.some(other=>other.id!==b&&regionNameKey(other.label)===key)){
        announce(key?"Dieser Regionsname ist im Dokument bereits vergeben.":"Gib einen Namen für die Region ein.");return;
      }
      r.label=label;
    } else if(name==="regionPurpose"){
      r.purpose=value;draft(a).segmentPreview=false;draft(a).selected=b;
    } else if(name==="regionVoice"){
      r.voice=value===""?"":Number(value);
      if(r.notation!==undefined&&!editions(r.voice).includes(r.notation))r.notation="";
    } else if(name==="regionNotation")r.notation=value;
    else if(name==="regionWork")r.work=value;
    else {
      const n=Number(value);if(!Number.isFinite(n))return;
      if(c==="x")r.x=Math.max(0,Math.min(100-r.w,n));
      if(c==="y")r.y=Math.max(0,Math.min(100-r.h,n));
      if(c==="w")r.w=Math.max(2,Math.min(100-r.x,n));
      if(c==="h")r.h=Math.max(2,Math.min(100-r.y,n));
    }
    r.checked=false;
    changeRegions(q,next);return;
  }
  if(Object.hasOwn(scanDefaults,name)||["profile","toneMode","threshold"].includes(name)){
    const d=scanDraft(a);
    if(name==="profile"){
      const profile=s.scanProfiles?.find(p=>p.id===value)?.values||scanProfiles[value];
      if(profile)Object.assign(d,scanValues(profile));
      d.profile=value;d.profileModified=false;
    } else {
      if(scanRanges[name]&&(!value||!Number.isFinite(Number(value))))return;
      d[name]=scanRanges[name]?clampNumber(Number(value),...scanRanges[name]):name==="toneMode"?value:Number(value);
      d.profileModified=Boolean(d.profile);
    }
    d.derivative=null;return;
  }
  if(key==="cellVoice"||key==="cellNotation"){
    const p=project(),[slot,mem]=s.matrixCell.split(":");
    const current=resolve(p,p.positions.find(v=>v.id===slot),p.participants.find(v=>v.id===mem),s.works);
    const d=s.forms["cell:"+s.matrixCell]||={voice:current.voice,notation:current.notation};
    if(key==="cellVoice"&&value!==""){d.voice=Number(value);if(!editions(d.voice).includes(d.notation))d.notation="";}
    if(key==="cellNotation")d.notation=value;
    return;
  }
  if(name==="output"){
    if(a==="kind"){selectOutputKind(s,project(),value);s.forms.outputPreview="";return;}
    const d=s.forms["output:"+project().id]||={};
    if(a==="layout"&&value.startsWith("template:")){
      const t=s.printTemplates.find(t=>t.id===value.split(":")[1]);if(t)Object.assign(d,{layout:t.layout,template:value,margin:t.margin,profile:structuredClone(t.profile)});
    } else {d[a]=value;if(a==="layout"){d.template="";d.margin=14;delete d.profile;}}

    d.ack=false;d.scaleAck=false;s.forms.outputPreview="";return;
  }
  if(key==="historySlot")s.forms.historyReplacement="";
  if(["historyMode","historySheet","historySlot"].includes(key)&&s.forms.historyId)page("history-"+s.forms.historyId).page=1;
  s.forms[key]=value;
}
document.addEventListener("change",event=>{
  const el=event.target;if(!el.dataset.key)return;
  if(el.closest("dialog")){
    if(el.dataset.key==="voice"){
      const sel=dialog.querySelector('[data-key="notation"]');
      if(sel){
        const choices=editions(Number(el.value)), previous=sel.value;
        const chosen=choices.includes(previous)?previous:"";
        sel.innerHTML=(chosen?"":option("","Notation auswählen",""))+choices.map(n=>option(n,n,chosen)).join("");
      }
    }return;
  }
  setField(el.dataset.key,el.value);if(el.dataset.key==="bookletNumber")save();else render();
});
document.addEventListener("input",event=>{
  const el=event.target;
  if(el.closest("dialog")||!el.dataset.key)return;
  if(el.type==="search"){setField(el.dataset.key,el.value);render();}
  if(el.type==="range"){
    const output=el.parentElement.querySelector("output");
    if(output)output.value=el.value+(el.dataset.unit||"");
    const exact=el.closest(".print-range, .scan-range")?.querySelector("input[type=number]");
    if(exact)exact.value=el.value;
  }
  if(el.dataset.key==="bookletNumber"){s.forms.bookletNumber=el.value;save();}
});
document.addEventListener("keydown",event=>{
  if(dialog.open)return;
  if(nudgeScanFrame(event)||nudgePrint(event))return;
  if(event.key==="Escape"&&workspace.querySelector(".region-context")){
    const menu=workspace.querySelector(".region-context");
    draft(menu.closest("[data-region-frame]").dataset.regionFrame).regionMenu=null;render();return;
  }
  if(event.key==="Escape"&&s.expanded){s.expanded="";render();return;}
  if(event.key==="Enter"&&event.target.matches('input[data-key^="printExact:"],input[data-key^="sheetPage:"],.scan-exact input,input[data-key^="regionName:"]')){event.preventDefault();event.target.blur();return;}
  if(event.key==="Enter"&&event.target.matches("input[data-key=bookletNumber]")){event.preventDefault();act("booklet-go",s.archiveId);return;}
  if(event.altKey&&route[0]==="eingang"&&["ArrowLeft","ArrowRight"].includes(event.key)){
    event.preventDefault();act("queue-step",event.key==="ArrowLeft"?"-1":"1");return;
  }
  if(event.target.matches("input,select,textarea"))return;
  if(event.key==="/"&&!event.ctrlKey&&!event.metaKey){event.preventDefault();act("global-search","");}
  if(["ArrowLeft","ArrowRight"].includes(event.key)){
    const direction=event.key==="ArrowLeft"?"-1":"1";
    const v=event.target.closest("[data-viewer]");
    if(v){event.preventDefault();act(v.dataset.pageAction||"pdf-step",(v.dataset.pageTarget||v.dataset.viewer)+":"+direction);}
  }
});
function dragPoint(event,element){
  const r=element.getBoundingClientRect();
  return {x:Math.min(100,Math.max(0,(event.clientX-r.left)*100/r.width)),y:Math.min(100,Math.max(0,(event.clientY-r.top)*100/r.height))};
}
document.addEventListener("pointerdown",event=>{
  if(event.button!==0)return;
  const box=event.target.closest('.region[data-selected="true"]');
  const overlay=event.target.closest(".region-overlay");
  if(box&&overlay&&!overlay.classList.contains("draw")){
    const [key,id]=box.dataset.regionBox.split(":"), q=queueItem(key);
    const original=q&&regionsFor(s,q).find(r=>r.id===id);
    if(!original||q.status==="Freigegeben")return;
    box.setPointerCapture(event.pointerId);
    drag={box,original,q,el:overlay,start:dragPoint(event,overlay),resize:event.target.matches(".region-corner")};
    return;
  }
  const el=event.target.closest(".region-overlay.draw");if(!el)return;
  const start=dragPoint(event,el), mark=document.createElement("span");mark.className="region drawing";el.append(mark);
  el.setPointerCapture(event.pointerId);drag={el,start,mark};
});
document.addEventListener("pointermove",event=>{
  if(!drag)return;
  const end=dragPoint(event,drag.el),{start,mark,box,original,resize}=drag;
  if(box){
    const dx=end.x-start.x,dy=end.y-start.y;
    const updated=resize?{...original,w:clampNumber(original.w+dx,2,100-original.x),h:clampNumber(original.h+dy,2,100-original.y)}:
      {...original,x:clampNumber(original.x+dx,0,100-original.w),y:clampNumber(original.y+dy,0,100-original.h)};
    drag.updated=updated;
    Object.assign(box.style,{left:updated.x+"%",top:updated.y+"%",width:updated.w+"%",height:updated.h+"%"});
    return;
  }
  Object.assign(mark.style,{left:Math.min(start.x,end.x)+"%",top:Math.min(start.y,end.y)+"%",width:Math.abs(start.x-end.x)+"%",height:Math.abs(start.y-end.y)+"%"});
});
document.addEventListener("pointercancel",()=>{if(drag){drag.mark?.remove();const moved=!!drag.box;drag=null;if(moved)render();}});
document.addEventListener("pointerup",event=>{
  if(!drag)return;
  const {el,start,mark,updated,original,q:edited}=drag;drag=null;
  if(edited){
    if(updated&&["x","y","w","h"].some(key=>Math.abs(updated[key]-original[key])>.15)){
      const rect=Object.fromEntries(["x","y","w","h"].map(key=>[key,Math.round(updated[key]*10)/10]));
      changeRegions(edited,regionsFor(s,edited).map(r=>r.id===original.id?{...r,...rect,checked:false}:r));render();
    }
    return;
  }
  mark.remove();
  const end=dragPoint(event,el),q=queueItem(el.dataset.regionFrame);
  if(!q||q.status==="Freigegeben")return;
  const w=Math.round(Math.abs(start.x-end.x)),height=Math.round(Math.abs(start.y-end.y));
  if(w<2||height<2){announce("Ziehe eine Fläche von mindestens 2 % des Notenblatts auf.");return;}
  const r={id:id(),page:page("review-"+q.id).page||1,x:Math.floor(Math.min(start.x,end.x)),y:Math.floor(Math.min(start.y,end.y)),w,h:height,
    label:uniqueRegionName(regionsFor(s,q),"Region "+(regionsFor(s,q).length+1)),purpose:"evidence",voice:"",work:""};
  changeRegions(q,[...regionsFor(s,q),r]);Object.assign(draft(q.id),{selected:r.id,drawing:false});render();
  workspace.querySelector('[data-key="regionName:'+q.id+':'+r.id+'"]')?.select();
});
let layoutResize, transfer;
const clampNumber=(value,min,max)=>Math.max(min,Math.min(max,value));
const resizeSelector="[data-resize-column],[data-archive-divider],[data-resize-grid],[data-resize-split]";
function splitContainer(handle){return handle.closest("[data-adjustable-split],.archive-stage");}
function setArchiveWidth(handle,width) {
  if(handle.dataset.resizeSplit){
    const key=handle.dataset.resizeSplit, widths=s.forms.splitWidths||={};
    widths[key]=Math.round(clampNumber(width,28,78));
    splitContainer(handle).style.setProperty("--workspace-split",widths[key]+"%");
    handle.setAttribute("aria-valuenow",widths[key]);
  } else if(handle.dataset.resizeGrid) {
    const grid=handle.closest("[data-grid]"), key=handle.dataset.resizeGrid;
    const tables=s.forms.tables||={}, prefs=tables[grid.dataset.grid]||={}, widths=prefs.widths||={};
    widths[key]=Math.round(clampNumber(width,55,550));
    grid.querySelector('[data-width-grid="'+key+'"]').style.width=widths[key]+"px";
  } else if(handle.matches("[data-archive-divider]")){
    s.filter.split=Math.round(clampNumber(width,28,72));
    handle.closest(".archive-stage").style.setProperty("--archive-split",s.filter.split+"%");
    handle.setAttribute("aria-valuenow",s.filter.split);
  } else {
    const key=handle.dataset.resizeColumn;
    const widths=s.filter.columnWidths||={};
    widths[key]=Math.round(clampNumber(width,55,550));
    workspace.querySelector('[data-width-column="'+key+'"]').style.width=widths[key]+"px";
  }
}
document.addEventListener("pointerdown",event=>{
  const handle=event.target.closest(resizeSelector);
  if(!handle||event.button!==0)return;
  handle.setPointerCapture(event.pointerId);
  layoutResize={handle,x:event.clientX,initial:handle.closest("th")?.getBoundingClientRect().width};
});
document.addEventListener("pointermove",event=>{
  if(!layoutResize)return;
  const {handle,x,initial}=layoutResize;
  if(initial){setArchiveWidth(handle,initial+event.clientX-x);return;}
  const rect=splitContainer(handle).getBoundingClientRect();
  setArchiveWidth(handle,(event.clientX-rect.x)*100/rect.width);
});
function endLayoutResize(){
  if(!layoutResize)return;
  layoutResize=null;save();render();
}
document.addEventListener("pointerup",endLayoutResize);
document.addEventListener("pointercancel",endLayoutResize);
document.addEventListener("dblclick",event=>{
  const handle=event.target.closest("[data-resize-column],[data-resize-grid]");
  if(!handle)return;
  const key=handle.dataset.resizeGrid||handle.dataset.resizeColumn;
  const scope=handle.closest("[data-grid]")||workspace;
  const cells=handle.dataset.resizeGrid?"data-grid-cell":"data-archive-cell";
  const canvas=document.createElement("canvas").getContext("2d");
  let widest=handle.closest("th").querySelector("button").scrollWidth;
  for(const cell of scope.querySelectorAll('['+cells+'="'+key+'"]')){
    const parts=cell.children.length?[...cell.children]:[cell];
    for(const text of parts){
      const style=getComputedStyle(text);
      canvas.font=style.fontWeight+" "+style.fontSize+" "+style.fontFamily;
      widest=Math.max(widest,canvas.measureText(text.textContent.trim()).width);
    }
  }
  setArchiveWidth(handle,widest+32);save();
});
document.addEventListener("keydown",event=>{
  const handle=event.target.closest(resizeSelector);
  if(!handle||!["ArrowLeft","ArrowRight"].includes(event.key))return;
  event.preventDefault();
  const direction=event.key==="ArrowLeft"?-1:1;
  const initial=handle.closest("th")?.getBoundingClientRect().width;
  setArchiveWidth(handle,initial?initial+direction*12:Number(handle.getAttribute("aria-valuenow"))+direction*2);
  save();
});
function clearDropMarks(){
  for(const node of workspace.querySelectorAll(".drag-over,.drop-before,.drop-after"))node.classList.remove("drag-over","drop-before","drop-after");
}
document.addEventListener("dragstart",event=>{
  const handle=event.target.closest("[data-drag-column],[data-drag-slot],[data-drag-work]");
  if(!handle)return;
  const {dragColumn,dragSlot,dragWork}=handle.dataset;
  transfer=dragColumn?{type:"column",key:dragColumn}:dragSlot?{type:"slot",key:dragSlot}:{type:"work",key:dragWork};
  event.dataTransfer.setData("text/plain",transfer.key);
});
function dropTarget(event){
  if(!transfer)return null;
  if(transfer.type==="column")return event.target.closest("[data-column]");
  return event.target.closest("[data-drop-slot],[data-drop-list]");
}
function dropAfter(event,target){
  const r=target.getBoundingClientRect();
  return transfer.type==="column"?event.clientX>=r.left+r.width/2:event.clientY>=r.top+r.height/2;
}
document.addEventListener("dragover",event=>{
  const target=dropTarget(event);
  if(!target)return;
  event.preventDefault();clearDropMarks();
  target.classList.add(target.dataset.dropSlot?(dropAfter(event,target)?"drop-after":"drop-before"):"drag-over");
});
document.addEventListener("drop",event=>{
  const target=dropTarget(event);
  if(!target)return;
  event.preventDefault();
  const {type,key}=transfer, after=dropAfter(event,target);
  transfer=null;clearDropMarks();
  if(type==="column"){
    const anchor=target.dataset.column;
    if(key===anchor)return;
    const order=archiveColumns(s).filter(k=>k!==key);
    order.splice(order.indexOf(anchor)+Number(after),0,key);
    s.filter.columnOrder=order;
  } else {
    const p=project(), anchor=target.dataset.dropSlot;
    if(!p||key===anchor)return;
    const moving=type==="slot"?p.positions.find(slot=>slot.id===key):
      s.works.some(w=>w.id===key)?{id:id(),work:key}:null;
    if(!moving)return;
    updateProject(s,p=>{
      const list=p.positions.filter(slot=>slot.id!==moving.id);
      const ix=anchor?list.findIndex(slot=>slot.id===anchor):-1;
      list.splice(ix<0?list.length:ix+Number(after),0,moving);
      p.positions=list;
    });
    s.forms.replace="";
    announce(type==="slot"?"Gemeinsame Reihenfolge gespeichert.":"Werk zur gemeinsamen Stückliste hinzugefügt.");
  }
  render();
});
document.addEventListener("dragend",()=>{transfer=null;clearDropMarks();});
function openRegionMenu(box,x,y){
  const [key,regionKey]=box.dataset.regionBox.split(":"), q=queueItem(key);
  if(!q||q.status==="Freigegeben")return;
  const d=draft(key);
  d.selected=regionKey;d.drawing=false;d.regionMenu={id:regionKey,x,y};
  render();
  workspace.querySelector(".region-context button")?.focus({preventScroll:true});
}
document.addEventListener("contextmenu",event=>{
  const box=event.target.closest("[data-region-box]");
  if(!box||!box.closest(".region-overlay"))return;
  event.preventDefault();
  const {x,y}=dragPoint(event,box.closest(".region-overlay"));
  openRegionMenu(box,x,y);
});
document.addEventListener("click",event=>{
  const menu=workspace.querySelector(".region-context");
  if(menu&&!event.target.closest(".region-context,[data-region-box]")){
    const key=menu.closest("[data-region-frame]").dataset.regionFrame;
    draft(key).regionMenu=null;menu.remove();
  }
});
let cornerDrag;
function pointEdit(address,x,y){
  const [key,id,rawIndex]=address.split(":"), q=queueItem(key);
  const region=q&&regionsFor(s,q).find(r=>r.id===id);
  if(!region||q.status==="Freigegeben")return null;
  const points=regionPoints(region).map(([a,b],i)=>i===Number(rawIndex)?
    [x===undefined?a:Math.round(clampNumber(x,0,100)*10)/10,y===undefined?b:Math.round(clampNumber(y,0,100)*10)/10]:[a,b]);
  return validRegionPoints(points)?{q,region,points}:null;
}
function savePoint(edit){
  if(edit)changeRegions(edit.q,regionsFor(s,edit.q).map(r=>r.id===edit.region.id?{...r,points:edit.points,checked:false}:r));
}
document.addEventListener("pointerdown",event=>{
  const handle=event.target.closest("[data-region-point]");
  if(!handle||event.button!==0)return;
  handle.setPointerCapture(event.pointerId);
  cornerDrag={handle,overlay:handle.closest(".region-overlay"),address:handle.dataset.regionPoint};
});
document.addEventListener("pointermove",event=>{
  if(!cornerDrag)return;
  const {handle,overlay,address}=cornerDrag, {x,y}=dragPoint(event,overlay);
  const edit=pointEdit(address,x,y);if(!edit)return;
  cornerDrag.edit=edit;
  const i=Number(address.split(":").at(-1)),[left,top]=edit.points[i];
  handle.style.left=left+"%";handle.style.top=top+"%";
  const polygon=[...overlay.querySelectorAll("polygon")].find(p=>p.dataset.regionBox===address.slice(0,address.lastIndexOf(":")));
  polygon?.setAttribute("points",edit.points.map(p=>p.join(",")).join(" "));
});
document.addEventListener("pointerup",()=>{
  if(!cornerDrag)return;
  savePoint(cornerDrag.edit);cornerDrag=null;render();
});
document.addEventListener("pointercancel",()=>{if(cornerDrag){cornerDrag=null;render();}});
document.addEventListener("keydown",event=>{
  if(dialog.open)return;
  const box=event.target.closest("[data-region-box]");
  if(box&&(event.key==="ContextMenu"||event.shiftKey&&event.key==="F10")){
    event.preventDefault();
    const rect=box.getBoundingClientRect();
    const {x,y}=dragPoint({clientX:rect.left,clientY:rect.top},box.closest(".region-overlay"));
    openRegionMenu(box,x,y);return;
  }
  const corner=event.target.closest("[data-region-point]");
  if(!corner||!event.key.startsWith("Arrow"))return;
  event.preventDefault();
  const address=corner.dataset.regionPoint;
  const [key,id,i]=address.split(":");
  const r=regionsFor(s,queueItem(key)).find(r=>r.id===id);
  if(!r)return;
  const [x,y]=regionPoints(r)[Number(i)];
  const movement={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];
  if(!movement)return;
  savePoint(pointEdit(address,x+movement[0],y+movement[1]));
  render();
  [...workspace.querySelectorAll("[data-region-point]")].find(el=>el.dataset.regionPoint===address)?.focus({preventScroll:true});
});
function drawScanFrame(frame,corners){
  if(!corners||!validRegionPoints(corners))return;
  scanDraft(frame.dataset.scanBoundary).corners=corners;
  const move=(selector,x,y)=>{
    const handle=frame.querySelector(selector);
    handle.style.left=x+"%";handle.style.top=y+"%";
  };
  corners.forEach(([x,y],i)=>{
    const [nx,ny]=corners[(i+1)%4];
    move(`[data-scan-corner="${i}"]`,x,y);
    move(`[data-scan-edge="${i}"]`,(x+nx)/2,(y+ny)/2);
  });
  frame.querySelector("polygon").setAttribute("points",corners.map(pair=>pair.join(",")).join(" "));
}
function finishScanFrame(frame,initial){
  const edit=scanDraft(frame.dataset.scanBoundary);
  if(JSON.stringify(scanValues(edit).corners)!==JSON.stringify(initial)){
    edit.derivative=null;edit.profileModified=Boolean(edit.profile);
  }
  render();
}
function nudgeScanFrame(event){
  const handle=event.target.closest("[data-scan-corner], [data-scan-edge]");
  const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];
  if(!handle||!dir)return false;
  event.preventDefault();
  const frame=handle.closest("[data-scan-boundary]"), edge=handle.hasAttribute("data-scan-edge");
  const index=Number(handle.dataset.scanEdge??handle.dataset.scanCorner),step=event.shiftKey?2:.25;
  const initial=scanValues(scanDraft(frame.dataset.scanBoundary)).corners;
  const [x,y]=initial[index], dx=dir[0]*step,dy=dir[1]*step;
  const corners=edge?shiftScanEdge(initial,index,dx,dy):
    initial.map((point,i)=>i===index?[clampNumber(x+dx,0,100),clampNumber(y+dy,0,100)]:point);
  drawScanFrame(frame,corners);finishScanFrame(frame,initial);
  workspace.querySelector(`[data-scan-${edge?"edge":"corner"}="${index}"]`)?.focus({preventScroll:true});
  return true;
}
let scanDrag;
document.addEventListener("pointerdown",event=>{
  const handle=event.target.closest("[data-scan-corner], [data-scan-edge]");
  if(!handle||event.button!==0)return;
  handle.setPointerCapture(event.pointerId);
  const frame=handle.closest("[data-scan-boundary]");
  scanDrag={frame,handle,start:dragPoint(event,frame),initial:scanValues(scanDraft(frame.dataset.scanBoundary)).corners};
});
document.addEventListener("pointermove",event=>{
  if(!scanDrag)return;
  const {frame,handle,start,initial}=scanDrag;
  const {x,y}=dragPoint(event,frame);
  const corners=handle.hasAttribute("data-scan-edge")?shiftScanEdge(initial,Number(handle.dataset.scanEdge),x-start.x,y-start.y):
    initial.map((point,i)=>i===Number(handle.dataset.scanCorner)?[Math.round(x*10)/10,Math.round(y*10)/10]:point);
  drawScanFrame(frame,corners);
});
document.addEventListener("pointerup",()=>{
  if(!scanDrag)return;
  const {frame,initial}=scanDrag;
  scanDrag=null;finishScanFrame(frame,initial);
});
document.addEventListener("pointercancel",()=>{
  if(!scanDrag)return;
  scanDraft(scanDrag.frame.dataset.scanBoundary).corners=scanDrag.initial;
  scanDrag=null;render();
});
function updatePlacement(editorKey,logical,patch){
  const editor=s.forms.printEdits?.[editorKey];
  if(!editor)return;
  const placement=editor.placements[logical]||={};
  Object.assign(placement,patch,{precise:true});
  editor.logical=logical;editor.follow=true;
}
let printDrag;
function placementShift(handle,dx,dy){
  const overlay=handle.closest(".print-overlay"), bounds=overlay.getBoundingClientRect();
  const freeX=Number(handle.dataset.freeX)*bounds.width/Number(overlay.dataset.printWidth);
  const freeY=Number(handle.dataset.freeY)*bounds.height/Number(overlay.dataset.printHeight);
  const x=Number(handle.dataset.anchorX),y=Number(handle.dataset.anchorY);
  return {anchorX:freeX?clampNumber(x+100*dx/freeX,0,100):x,
    anchorY:freeY?clampNumber(y+100*dy/freeY,0,100):y,freeX,freeY,x,y};
}
document.addEventListener("pointerdown",event=>{
  const handle=event.target.closest("[data-print-drag]");
  if(!handle||event.button!==0)return;
  handle.setPointerCapture(event.pointerId);
  printDrag={handle,x:event.clientX,y:event.clientY};
});
document.addEventListener("pointermove",event=>{
  if(!printDrag)return;
  const {handle,x,y}=printDrag;
  const shift=placementShift(handle,event.clientX-x,event.clientY-y);
  handle.style.transform=`translate(${(shift.anchorX-shift.x)*shift.freeX/100}px,${(shift.anchorY-shift.y)*shift.freeY/100}px)`;
  printDrag.shift=shift;
});
document.addEventListener("pointerup",()=>{
  if(!printDrag)return;
  const {handle,shift}=printDrag;
  printDrag=null;
  if(!shift)return;
  updatePlacement(handle.dataset.printDrag,handle.dataset.logical,
    {anchorX:Math.round(shift.anchorX*10)/10,anchorY:Math.round(shift.anchorY*10)/10});
  render();
});
document.addEventListener("pointercancel",()=>{
  if(printDrag){printDrag.handle.style.transform="";printDrag=null;}
});
function nudgePrint(event){
  const handle=event.target.closest("[data-print-drag]");
  const dir={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];
  if(!handle||!dir)return false;
  event.preventDefault();
  const key=handle.dataset.printDrag,logical=handle.dataset.logical;
  updatePlacement(key,logical,{anchorX:clampNumber(Number(handle.dataset.anchorX)+dir[0],0,100),
    anchorY:clampNumber(Number(handle.dataset.anchorY)+dir[1],0,100)});
  render();workspace.querySelector("[data-print-drag]")?.focus({preventScroll:true});
  return true;
}
readRoute();
