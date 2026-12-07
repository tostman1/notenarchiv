import {demo,id,voices,editions,fixtures,resolve} from "./data.mjs";
import {home,archive,review,settings,launcher,openCount,addWork,regionsFor,filteredQueue,archiveRows} from "./views.mjs";
import {projects,projectTabs,exportView,sampleHistory,makeOutput,updateProject,presets} from "./projects.mjs";
import {renderViewers} from "./viewer.mjs";
import {button,h,icon,input,select,voiceSelect,notationSelect,tool,attr,option,normalized} from "./ui.mjs";
import {scoreAction,scoreField,scoreModal,scoreSubmit,scoreScenario} from "./scores.mjs";

const storage="notenarchiv-prototype-v1", $=selector=>document.querySelector(selector);
const workspace=$("#workspace"), dialog=$("#dialog"), rail=$("#rail"), bar=$("#bar");
const nav=[["übersicht","Übersicht","home"],["archiv","Notenarchiv","archive"],["eingang","Eingang und Prüfung","inbox"],
  ["projekte","Projekte","projects"],["ausgaben","Ausgaben","export"],["einstellungen","Einstellungen","settings"]];
let s;
try {const saved=JSON.parse(localStorage.getItem(storage));s=saved?.version===1?saved:demo();} catch {s=demo();}
let route=[], generated={}, modal=null, noticeTimer, baseHash, redrawToken, drag;
const scroll=new Map(), totals=new Map(), observed=new Set();
document.addEventListener("pdfrenderdata",event=>totals.set(event.detail.id,event.detail.total));
const save=()=>localStorage.setItem(storage,JSON.stringify(s));
const project=()=>s.projects.find(p=>p.id===s.projectId);
const queueItem=key=>s.queue.find(q=>q.id===key);
const currentQ=()=>filteredQueue(s).find(q=>q.id===s.reviewId)??filteredQueue(s)[0];
const draft=key=>s.drafts[key]||={};
const page=key=>s.pages[key]||={};
const toggle=(array,value)=>array.includes(value)?array.filter(x=>x!==value):[...array,value];
const context=()=>({s,project:project(),generated,route,announce,goto,openDialog,closeDialog,render,draft,page,observed});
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
function readRoute() {
  const [path,query]=(location.hash.slice(1)||"archiv").split("?");
  route=path.split("/").map(part=>{try{return decodeURIComponent(part);}catch{return part;}});
  const [locationName,key,tab]=route, params=new URLSearchParams(query);
  if(locationName==="szenario"){startScenario(key);return;}
  if(locationName==="archiv"&&s.works.some(w=>w.id===key))s.archiveId=key;
  if(locationName==="eingang"){if(params.has("filter"))s.reviewFilter=params.get("filter");if(queueItem(key))s.reviewId=key;}
  if(locationName==="projekte"&&s.projects.some(p=>p.id===key)){
    if(s.projectId!==key)Object.assign(s,{matrixCell:"",matrixPage:0,matrixCol:0,matrixQuery:"",matrixMissing:false,matrixBatch:[]});
    s.projectId=key;
    const i=["liste","personen","matrix","ausgabe","partituren"].indexOf(tab);
    if(i>=0)s.projectTab=projectTabs[i];
    if(params.has("missing"))s.matrixMissing=true;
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
      s.forms.historySheet="";return goto("ausgaben",true);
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
  <div class="nav-group"><div class="nav-title rail-text">Erprobung</div><a href="#szenarien" class="nav-link ${route[0]==="szenarien"?"active":""}" title="Szenarien" aria-label="Szenarien">${icon("bolt")}<span class="rail-text">Szenarien</span></a>
  <button class="nav-link" type="button" style="background:transparent" ${attr("feedback")} title="Rückmeldung" aria-label="Rückmeldung">${icon("help")}<span class="rail-text">Rückmeldung</span></button></div>
  <div class="rail-bottom"><div class="rail-footer rail-text">UX-Prototyp · Testdaten</div></div>`;
  bar.innerHTML=`<div class="crumb">${tool("Seitenleiste umschalten","panel","collapse-rail")}<span class="wide-only">Arbeitsplatz</span>${icon("right")}<strong>${h(current?.[1]||"Szenarien")}</strong></div>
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
    case "szenarien":return launcher();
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
  const focus=withFocus?focusSnapshot():null;
  for(const el of workspace.querySelectorAll("[data-scroll]"))scroll.set(el.dataset.scroll,[el.scrollTop,el.scrollLeft]);
  generated={};shell();workspace.innerHTML=screen();
  for(const el of workspace.querySelectorAll("[data-scroll]")){const p=scroll.get(el.dataset.scroll);if(p){el.scrollTop=p[0];el.scrollLeft=p[1];}}
  for(const el of workspace.querySelectorAll("[data-viewer]"))totals.set(el.dataset.viewer,Number(el.querySelector(".page-count")?.textContent.split("/")[1])||1);
  restoreFocus(focus);save();
  const token={};redrawToken=token;
  renderViewers(workspace,s,generated).then(()=>{
    if(token===redrawToken)for(const frame of workspace.querySelectorAll("[data-viewer^=review-] .paper-frame.ready"))observed.add(frame.closest("[data-viewer]").dataset.viewer);
  });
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
    return [w?"Projekt bearbeiten":"Projekt anlegen",input("Projektname","title",w?.title)+
      select("Projektformat","type",options(["Marschbuch","Konzertmappe"]),w?.type||"Marschbuch")+
      (w?`<div class="actions">${button("Duplizieren","project-duplicate",w.id)}${button(w.archived?"Wieder aktivieren":"Archivieren","project-archive",w.id)}</div>`:""),"Speichern"];
  }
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
      (batch?"":master?select("Ensemble","ensemble",options(["Blasorchester","Kleine Besetzung"]),m?.ensemble||"Blasorchester")+
        select("Status","active",[["true","Aktiv"],["false","Inaktiv"]],String(m?.active??true)):
        select("Ensemblerolle","role",[["","Keine"],...["1","2","3","4"].map(x=>[x,"Rolle "+x])],m?.role||"")),"Speichern"];
  }
  if(type==="template-edit"){
    const t=s.printTemplates.find(t=>t.id===value);
    return [t?"Druckvorlage bearbeiten":"Druckvorlage anlegen",input("Name","title",t?.name)+select("Anordnung","layout",options(presets),t?.layout||"Gemischt")+
      input("Rand (pt)","margin",t?.margin??14,{type:"number",min:0,max:40}),"Speichern"];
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
  v.feedbackText=dialog.querySelector("textarea")?.value||"";
  if(scoreSubmit(kind,value,v,context(),formError))return;
  if(["work-edit","new-project","edit-project","member-edit","guest-edit","template-edit"].includes(kind)&&!v.title.trim())return formError("Bitte einen Namen eingeben.");
  if(kind==="reset"){s=demo();observed.clear();scroll.clear();closeDialog();goto("archiv",true);announce("Demodaten zurückgesetzt.");return;}
  if(kind==="feedback"){
    if(!v.feedbackText.trim())return formError("Bitte eine Rückmeldung eingeben.");
    s.feedback.push({route:route.join("/"),mode:s.mode,component:v.component,text:v.feedbackText,created:new Date().toISOString()});
  } else if(kind==="work-edit"){
    if(!/^\d{1,3}:[0-5]\d$/.test(v.duration))return formError("Bitte als Minuten:Sekunden eingeben, z. B. 2:30.");
    const w=addWork(s,v,s.works.find(w=>w.id===value));s.archiveId=w.id;s.archiveTab="Stimmen";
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
    if(s.forms["output:"+target.id])s.forms["output:"+target.id].ack=false;
    closeDialog();s.projectTab="Stückliste";goto("projekte/"+target.id+"/liste");announce("Gemeinsame Stückliste ergänzt.");return;
  } else if(kind==="new-project"){
    const p={id:id(),title:v.title.trim(),type:v.type,revision:1,positions:[],participants:[],overrides:{},archived:false};
    s.projects.unshift(p);s.forms.replace="";closeDialog();goto("projekte/"+p.id+"/liste");announce("Projekt angelegt.");return;
  } else if(kind==="edit-project")updateProject(s,p=>{p.title=v.title.trim();p.type=v.type;});
  else if(kind==="import"){
    s.sessions.unshift({scope:v.scope,result:openCount(s)+" offene Demobelege · "+v.recognition,time:new Date().toLocaleString("de-AT")});
    s.reviewFilter="Offen";
  } else if(["member-edit","guest-edit","participant-edit","matrix-batch"].includes(kind)){
    const voice=Number(v.voice),notation=v.notation;
    if(v.voice===""||!editions(voice).includes(notation))return formError("Bitte eine kompatible Stimme und Notation wählen.");
    if(kind==="member-edit"){
      const old=s.members.find(m=>m.id===value),m={id:old?.id||id(),name:v.title.trim(),voice,notation,ensemble:v.ensemble,active:v.active==="true"};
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
  } else if(kind==="template-edit"){
    const old=s.printTemplates.find(t=>t.id===value),margin=Number(v.margin);
    if(!Number.isFinite(margin)||margin<0||margin>40)return formError("Wähle einen Rand von 0 bis 40 Punkt.");
    const data={id:old?.id||id(),name:v.title.trim(),layout:v.layout,margin};
    if(old)s.printTemplates[s.printTemplates.indexOf(old)]=data;else s.printTemplates.push(data);
  }
  closeDialog();render();announce(kind==="import"?"Indizierung simuliert. Belege sind in der Prüfliste.":"Lokal gespeichert.");
}
document.addEventListener("submit",event=>{if(event.target.id==="modal-form"){event.preventDefault();submit();}});

function invalidate(q){q.inspected=false;s.checked=s.checked.filter(key=>key!==q.id);}
function reviewReady(q){return q?.work && q.pdf && !fixtures[q.pdf].broken && q.role!=="Unklar" &&
  (q.role==="Partitur" ? !!q.scoreType : q.voice!=="") && !["Freigegeben","Fehler","Quelle fehlt","Unterbrochen"].includes(q.status);}
function confirm(items){
  if(!items.length||items.some(q=>!reviewReady(q)||!q.inspected)){announce("Nur gültige, einzeln gesichtete Dokumente können bestätigt werden.");return;}
  for(const q of items){
    const w=s.works.find(w=>w.id===q.work);w.version++;
    if(q.role==="Partitur"){
      w.scores||=[];w.scores.push({id:id(),label:q.name,type:q.scoreType,pdf:q.pdf,revision:w.version,confirmed:true});
    } else {
      w.missing=w.missing.filter(v=>v!==q.voice);w.approved||={};w.approved[q.voice]={pdf:q.pdf,source:q.name,revision:w.version};
    }
    q.status="Freigegeben";
  }
  s.checked=s.checked.filter(key=>!items.some(q=>q.id===key));
  for(const f of Object.values(s.forms))if(f&&typeof f==="object"&&"ack" in f)f.ack=false;
  announce(items.length+" geprüfte Zuordnung(en) im Demo-Archiv freigegeben.");
}
function changeRegions(q,next){
  const d=draft(q.id);d.undo=[...(d.undo||[]).slice(-11),structuredClone(regionsFor(s,q))];
  d.regions=next;d.segmentPreview=false;d.segmentApproved=false;invalidate(q);
}
function regionActions(action,value){
  const [key,regionKey,n]=value.split(":"),q=queueItem(key);if(!q)return;
  const d=draft(key),all=regionsFor(s,q), current=page("review-"+key).page||1;
  const index=all.findIndex(r=>r.id===regionKey),onPage=all.filter(r=>r.page===current);
  if(q.status==="Freigegeben"&&!["region-select","region-preview"].includes(action)){announce("Für eine bestätigte Quelle wird ein neuer Entwurf benötigt.");return;}
  const make=(values={})=>({id:id(),page:current,x:0,y:0,w:100,h:100,label:"Ganze Seite",voice:q.voice,...values});
  function put(next,r){changeRegions(q,next);d.selected=r?.id||"";}
  if(action==="region-select"){d.selected=regionKey;page("review-"+key).page=all[index]?.page||1;}
  if(action==="region-draw"){d.drawing=!d.drawing;d.segmentPreview=false;page("review-"+key).rotation=0;}
  if(action==="region-full"){const r=make();put([...all,r],r);}
  if(action==="region-split"){const r=make({w:50,label:"Linke Hälfte"});put([...all.filter(r=>r.page!==current),r,make({x:50,w:50,label:"Rechte Hälfte"})],r);}
  if(action==="region-merge"&&onPage.length>=2){
    const x=Math.min(...onPage.map(r=>r.x)),y=Math.min(...onPage.map(r=>r.y));
    const r=make({x,y,w:Math.max(...onPage.map(r=>r.x+r.w))-x,h:Math.max(...onPage.map(r=>r.y+r.h))-y,label:"Vereinte Fläche"});
    put([...all.filter(r=>r.page!==current),r],r);
  }
  if(action==="region-order"){
    const j=index+Number(n);if(index>=0&&j>=0&&j<all.length){const next=[...all];[next[index],next[j]]=[next[j],next[index]];put(next,all[index]);}
  }
  if(action==="region-remove")put(all.filter(r=>r.id!==regionKey));
  if(action==="region-undo"&&d.undo?.length){d.regions=d.undo.pop();d.selected="";d.segmentPreview=false;invalidate(q);}
  if(action==="region-preview"){d.segmentPreview=!d.segmentPreview;d.drawing=false;page("seg-"+key).page=1;}
  if(action==="region-save"&&d.segmentPreview&&all.length&&all.every(r=>(r.work||q.work)&&(r.role==="Partitur"?r.scoreType:r.voice!==""))){
    d.segmentApproved=true;d.savedRegions=structuredClone(all);announce("Logische Seitenfolge als lokale Demo-Revision gespeichert.");
  }
}
function pdfAction(action,value){
  const [key,n]=value.split(":"),v=page(key),total=totals.get(key)||1;
  if(action==="pdf-step")v.page=Math.max(1,Math.min(total,(v.page||1)+Number(n)));
  if(action==="pdf-page")v.page=Math.max(1,Math.min(total,Number(n)));
  if(action==="pdf-rotate")v.rotation=((v.rotation||0)+90)%360;
  if(action==="pdf-thumbs")v.thumbs=!v.thumbs;
  if(action==="pdf-expand")s.expanded=s.expanded===key?"":key;
  if(action==="pdf-text")v.textSearch=!v.textSearch;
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
  else if(action==="participant-all")updateProject(s,p=>s.members.filter(m=>m.active&&normalized(m.name+" "+voices[m.voice]?.name).includes(normalized(f.memberQuery))).forEach(m=>addParticipant(p,m)));
  else if(action==="participant-remove")
    updateProject(s,p=>{p.participants=p.participants.filter(m=>m.id!==value);Object.keys(p.overrides).filter(key=>key.endsWith(":"+value)).forEach(key=>delete p.overrides[key]);});
  else if(action==="matrix-missing"){s.matrixMissing=!s.matrixMissing;s.matrixPage=0;}
  else if(action==="matrix-page")s.matrixPage=Math.max(0,s.matrixPage+Number(value));
  else if(action==="matrix-col")s.matrixCol=Math.max(0,s.matrixCol+Number(value));
  else if(action==="matrix-cell"){if(s.matrixBatchMode)s.matrixBatch=toggle(s.matrixBatch||[],value);else s.matrixCell=value;}
  else if(action==="matrix-multiselect"){s.matrixBatchMode=!s.matrixBatchMode;if(!s.matrixBatchMode)s.matrixBatch=[];}
  else if(action==="matrix-save"){
    const d=f["cell:"+s.matrixCell],m=p.participants.find(m=>m.id===s.matrixCell?.split(":")[1]);
    if(d&&m&&editions(Number(d.voice)).includes(d.notation)&&voices[d.voice]?.family===voices[m.voice]?.family){
      updateProject(s,p=>{p.overrides[s.matrixCell]={voice:Number(d.voice),notation:d.notation};});delete f["cell:"+s.matrixCell];announce("Persönliche Positionswahl gespeichert.");
    }
  } else if(action==="matrix-inherit"){updateProject(s,p=>delete p.overrides[s.matrixCell]);delete f["cell:"+s.matrixCell];}
  else if(action==="matrix-recover"){
    if(value.startsWith("q")){s.reviewReturn="projekte/"+p.id+"/matrix";goto("eingang/"+value+"?filter=Alle");}
    else {s.archiveTab="Stimmen";goto("archiv/"+value);}
    return "navigation";
  } else if(action==="to-missing"){s.matrixMissing=true;goto("projekte/"+p.id+"/matrix?missing=1");return "navigation";}
  else if(action==="output-create"){
    const output=makeOutput(s,p);
    if(output){
      s.exports.unshift(output);f.outputPreview=output.id;announce("Demo-PDF erzeugt und mit festem Stand im Exportverlauf gespeichert.");
      requestAnimationFrame(()=>workspace.querySelector(".print-review")?.scrollIntoView({block:"start"}));
    }
    else announce("Prüfe die Auswahl und fehlende Noten vor dem Export.");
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
  if(openDialog(action,value))return;
  const f=s.forms,q=queueItem(value);
  if(scoreAction(action,value,context(),el))return;
  if(action.startsWith("review-tab:")){s.tabs["review:"+action.split(":")[1]]=value;render();return;}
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
    case "archive-tab":s.archiveTab=value;break;
    case "archive-options":s.filter.options=!s.filter.options;break;
    case "archive-columns":s.filter.columns=!s.filter.columns;break;
    case "archive-all":{
      const ids=archiveRows(s).map(w=>w.id);
      s.chosen=el.checked?[...new Set([...s.chosen,...ids])]:s.chosen.filter(id=>!ids.includes(id));break;
    }
    case "archive-check":s.chosen=toggle(s.chosen,value);break;
    case "filter-reset":Object.assign(s.filter,{query:"",genre:"",availability:"",duration:""});break;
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
    case "download-fixture":{const a=document.createElement("a");a.href="/media/"+value+".pdf";a.download=value+".pdf";a.click();return;}
    case "download-generated":if(generated[value])download(value+".pdf",generated[value].bytes);return;
    case "review-open":s.reviewId=value;syncReviewRoute();break;
    case "queue-step":{
      const list=filteredQueue(s),next=list[list.findIndex(q=>q.id===currentQ()?.id)+Number(value)];
      if(next){s.reviewId=next.id;syncReviewRoute();}break;
    }
    case "review-evidence":draft(value).evidence=!draft(value).evidence;break;
    case "review-check":s.checked=toggle(s.checked,value);break;
    case "inspect":
      if(!observed.has("review-"+value)){announce("Warte auf die gerenderte Vorschau und prüfe das Notenblatt.");return;}
      if(reviewReady(q)){q.inspected=true;announce("Sichtprüfung separat festgehalten. Die Zuordnung kann jetzt bestätigt werden.");}break;
    case "confirm-one":if(q)confirm([q]);break;
    case "batch-confirm":confirm(s.queue.filter(q=>s.checked.includes(q.id)));break;
    case "defer":if(q){q.status="Zurückgestellt";invalidate(q);announce("Dokument zurückgestellt. Es bleibt in der Prüfliste.");}break;
    case "recover":
      if(q){if(q.status!=="Unterbrochen")q.pdf="crop";q.status="Neue Datei";q.evidence="Neue Demo-Quelle bereitgestellt. Sichtprüfung und Zuordnung sind erneut erforderlich.";invalidate(q);observed.delete("review-"+value);announce("Wiederaufnahme simuliert. Die Quelle wartet auf Sichtprüfung.");}break;
    case "derivative-create":{
      const d=draft(value), record={id:id(),source:value,approved:false,settings:{deskew:d.deskew||0,border:d.border||0,contrast:d.contrast||100}};
      s.derivatives.push(record);d.derivative=record.id;announce("Derivat als lokaler Demo-Entwurf angelegt.");break;
    }
    case "derivative-approve":{
      const d=s.derivatives.find(d=>d.id===value);if(d)d.approved=true;announce("Derivat visuell freigegeben.");break;
    }
    case "history-open":f.historyId=value;f.historySlot="";f.historySheet="";break;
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
  const [name,a,b,c]=key.split(":");
  if(scoreField(key,value,context(),invalidate,changeRegions))return;
  if(name==="zoom"){page(a).zoom=value;return;}
  if(name==="sheetPage"){page(a).page=Number(value)||1;return;}
  if(name==="pdfQuery"){page(a).query=value;return;}
  if(["query","genre","availability","duration","sort"].includes(key)){s.filter[key]=value;return;}
  if(["mode","reviewFilter","matrixQuery"].includes(key)){s[key]=value;if(key==="matrixQuery")s.matrixPage=0;if(key==="reviewFilter")syncReviewRoute();return;}
  if(key==="archiveVoice"){
    if(value!=="")s.archiveVoice=Number(value);
    if(s.works.find(w=>w.id===s.archiveId)?.pdf==="booklet")page("arc-"+s.archiveId).page=1;
    return;
  }
  if(key==="archiveNotation"){s.tabs["notation:"+s.archiveId]=value;return;}
  if(name==="reviewVoice"||name==="reviewWork"){
    const q=queueItem(a);
    if(q.status!=="Freigegeben"){q[name==="reviewVoice"?"voice":"work"]=name==="reviewVoice"&&value!==""?Number(value):value;invalidate(q);}return;
  }
  if(name==="region"||name==="regionVoice"||name==="regionWork"){
    const q=queueItem(a);if(q.status==="Freigegeben")return;
    const next=regionsFor(s,q).map(r=>({...r})),r=next.find(r=>r.id===b);
    if(!r)return;
    if(name==="regionVoice")r.voice=value===""?"":Number(value);
    else if(name==="regionWork")r.work=value;
    else {
      const n=Number(value);if(!Number.isFinite(n))return;
      if(c==="x")r.x=Math.max(0,Math.min(100-r.w,n));
      if(c==="y")r.y=Math.max(0,Math.min(100-r.h,n));
      if(c==="w")r.w=Math.max(2,Math.min(100-r.x,n));
      if(c==="h")r.h=Math.max(2,Math.min(100-r.y,n));
    }
    changeRegions(q,next);return;
  }
  if(["deskew","border","contrast","profile"].includes(name)){
    const d=draft(a);
    if(name==="profile")Object.assign(d,value==="scan"?{deskew:-1,border:2,contrast:112}:{deskew:0,border:0,contrast:105},{profile:value});
    else d[name]=Number(value);
    d.derivative=null;return;
  }
  if(key==="cellVoice"||key==="cellNotation"){
    const p=project(),[slot,mem]=s.matrixCell.split(":");
    const current=resolve(p,p.positions.find(v=>v.id===slot),p.participants.find(v=>v.id===mem),s.works);
    const d=s.forms["cell:"+s.matrixCell]||={voice:current.voice,notation:current.notation};
    if(key==="cellVoice"&&value!==""){d.voice=Number(value);d.notation=editions(d.voice)[0];}
    if(key==="cellNotation")d.notation=value;
    return;
  }
  if(name==="output"){
    const d=s.forms["output:"+project().id]||={};
    if(a==="layout"&&value.startsWith("template:")){
      const t=s.printTemplates.find(t=>t.id===value.split(":")[1]);if(t)Object.assign(d,{layout:t.layout,template:value,margin:t.margin});
    } else {d[a]=value;if(a==="layout"){d.template="";d.margin=14;}}
    if(a==="kind"){d.layout=value==="Dirigiermappe"?"Partitur · Originalformat":s.layout;d.template="";}
    d.ack=false;d.scaleAck=false;s.forms.outputPreview="";return;
  }
  if(key==="historySlot"){s.forms.historySheet="";s.forms.historyReplacement="";}
  if(key==="historySheet")s.forms.historySlot="";
  if(["historySheet","historySlot"].includes(key)&&s.forms.historyId)page("history-"+s.forms.historyId).page=1;
  s.forms[key]=value;
}
document.addEventListener("change",event=>{
  const el=event.target;if(!el.dataset.key)return;
  if(el.closest("dialog")){
    if(el.dataset.key==="voice"){const sel=dialog.querySelector('[data-key="notation"]');if(sel)sel.innerHTML=editions(Number(el.value)).map(n=>option(n,n,n)).join("");}return;
  }
  setField(el.dataset.key,el.value);if(el.dataset.key==="bookletNumber")save();else render();
});
document.addEventListener("input",event=>{
  const el=event.target;
  if(el.closest("dialog")||!el.dataset.key)return;
  if(el.type==="search"){setField(el.dataset.key,el.value);render();}
  if(el.type==="range")el.parentElement.querySelector("output").value=el.value;
  if(el.dataset.key==="bookletNumber"){s.forms.bookletNumber=el.value;save();}
});
document.addEventListener("keydown",event=>{
  if(dialog.open)return;
  if(event.key==="Escape"&&s.expanded){s.expanded="";render();return;}
  if(event.key==="Enter"&&event.target.matches("input[data-key=bookletNumber]")){event.preventDefault();act("booklet-go",s.archiveId);return;}
  if(event.altKey&&route[0]==="eingang"&&["ArrowLeft","ArrowRight"].includes(event.key)){
    event.preventDefault();act("queue-step",event.key==="ArrowLeft"?"-1":"1");return;
  }
  if(event.target.matches("input,select,textarea"))return;
  if(event.key==="/"&&!event.ctrlKey&&!event.metaKey){event.preventDefault();act("global-search","");}
  if(["ArrowLeft","ArrowRight"].includes(event.key)){
    const direction=event.key==="ArrowLeft"?"-1":"1";
    const v=event.target.closest("[data-viewer]");
    if(v){event.preventDefault();act("pdf-step",v.dataset.viewer+":"+direction);}
  }
});
function dragPoint(event,element){
  const r=element.getBoundingClientRect();
  return {x:Math.min(100,Math.max(0,(event.clientX-r.left)*100/r.width)),y:Math.min(100,Math.max(0,(event.clientY-r.top)*100/r.height))};
}
document.addEventListener("pointerdown",event=>{
  const el=event.target.closest(".region-overlay.draw");if(!el||event.button!==0)return;
  const start=dragPoint(event,el), mark=document.createElement("span");mark.className="region drawing";el.append(mark);
  el.setPointerCapture(event.pointerId);drag={el,start,mark};
});
document.addEventListener("pointermove",event=>{
  if(!drag)return;
  const end=dragPoint(event,drag.el),{start,mark}=drag;
  Object.assign(mark.style,{left:Math.min(start.x,end.x)+"%",top:Math.min(start.y,end.y)+"%",width:Math.abs(start.x-end.x)+"%",height:Math.abs(start.y-end.y)+"%"});
});
document.addEventListener("pointercancel",()=>{if(drag){drag.mark.remove();drag=null;}});
document.addEventListener("pointerup",event=>{
  if(!drag)return;
  const {el,start,mark}=drag;drag=null;mark.remove();
  const end=dragPoint(event,el),q=queueItem(el.dataset.regionFrame);
  if(!q||q.status==="Freigegeben")return;
  const w=Math.round(Math.abs(start.x-end.x)),height=Math.round(Math.abs(start.y-end.y));
  if(w<2||height<2){announce("Ziehe eine Fläche von mindestens 2 % des Notenblatts auf.");return;}
  const r={id:id(),page:page("review-"+q.id).page||1,x:Math.floor(Math.min(start.x,end.x)),y:Math.floor(Math.min(start.y,end.y)),w,h:height,
    label:"Region "+(regionsFor(s,q).length+1),voice:q.voice};
  changeRegions(q,[...regionsFor(s,q),r]);Object.assign(draft(q.id),{selected:r.id,drawing:false});render();
});
readRoute();
