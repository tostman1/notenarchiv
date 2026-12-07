import {voices, editions, fixtures, id, resolve, availableParticipants, orchestraNames, invalidateOutputAcknowledgement} from "./data.mjs";
import {encode, source, textPage, printPlan, printProfile, paperKinds, printEdges, ptToMm, contentsOptions, contentsPages} from "./pdf.mjs";
import {resolveScore} from "./score-data.mjs";
import {projectScores} from "./scores.mjs";
import {catalogFilters,matchingWorks} from "./views.mjs";
import {viewer} from "./viewer.mjs";
import {h, icon, button, tool, link, status, tabs, select, input, search, voiceSelect, notationSelect, empty, heading, normalized, attr, tableGrid, splitAttrs, splitDivider} from "./ui.mjs";

export const projectTabs=["Stückliste","Teilnehmende","Matrix","Vorprüfung & Export","Partituren"];
const scoreLayouts=["Partitur · Originalformat","Partitur · A4 skaliert","Partitur · Sonderformat 240 × 320"];
const participant = (p,id) => p.participants.find(m=>m.id===id) || p.participants[0];
export const presets = ["Gemischt","A5 · 2 auf A4","A5 · 4 auf A3","Marschbuch 170 × 120","Duplex · fortlaufend","A5 · Schnittstapel","A5 · gefalztes Heft"];
export const slotTitle = (s,p,slot) => s.works.find(w=>w.id===slot.work)?.title || "Reserve";
function projectFolders(projects,depth=0){
  const groups=new Map(),rows=[];
  for(const p of projects){
    const folder=p.folder?.split("/")[depth];
    if(folder){if(!groups.has(folder))groups.set(folder,[]);groups.get(folder).push(p);}
    else rows.push(`<a class="task-row" href="#projekte/${h(p.id)}">${p.emoji?`<span aria-hidden="true">${h(p.emoji)}</span>`:icon("projects")}<span class="text"><strong>${h(p.title)}</strong><small>${h(p.type)} · ${p.positions.length} Positionen · ${p.participants.length} Personen</small></span>${icon("right")}</a>`);
  }
  return [...[...groups].sort(([a],[b])=>a.localeCompare(b,"de",{numeric:true})).map(([folder,entries])=>
    `<details class="project-folder"><summary>${h(folder)} <span class="chip">${entries.length}</span></summary>${projectFolders(entries,depth+1)}</details>`),...rows].join("");
}
export function projects(s, p, generated) {
  if (!p) return heading("Marschbuch und Mappen","Projekte","Gemeinsame Stücklisten, Teilnehmende und Ausgaben.",
    button("Neues Projekt","new-project","",{kind:"primary",glyph:"plus"})) +
    `<section class="surface stack"><h2>Aktive Projekte</h2><div class="task-list">${projectFolders(s.projects.filter(p=>!p.archived))||"<p>Keine aktiven Projekte.</p>"}</div><details class="project-folder"><summary>Archivierte Projekte <span class="chip">${s.projects.filter(p=>p.archived).length}</span></summary>${projectFolders(s.projects.filter(p=>p.archived))||"<p>Keine archivierten Projekte.</p>"}</details></section>`;
  const tab=s.projectTab;
  const actions=link("Alle Projekte","projekte","left","btn")+button("Projekt bearbeiten","edit-project",p.id,{glyph:"settings"});
  let content = tab==="Teilnehmende" ? participants(s,p) : tab==="Matrix" ? matrix(s,p,generated) :
    tab==="Vorprüfung & Export" ? preflight(s,p,generated) : tab==="Partituren" ? projectScores(s,p) : pieces(s,p);
  return heading("Projekt / "+p.type,[p.emoji,p.title].filter(Boolean).join(" "),p.positions.length+" gemeinsame Positionen · "+p.participants.length+" Teilnehmende · Revision "+p.revision,actions) +
    `<div class="project-context">${tabs(projectTabs,tab,"project-tab")}<div class="project-content">${content}</div></div>`;
}
function pieces(s,p) {
  const pos=s.forms.replace && p.positions.find(slot=>slot.id===s.forms.replace);
  const filters={...s.forms.pieceFacets,query:s.forms.pieceQuery};
  const results=matchingWorks(s.works,filters);
  const localSlots=p.positions.map((slot,i)=>({slot,i,title:slotTitle(s,p,slot)}));
  return `<p class="simple-guide info">Füge Werke hinzu oder reserviere eine Nummer. Die Liste gilt für alle Teilnehmenden.</p>
    <div ${splitAttrs(s,"piece-list")}><section class="surface stack drop-list" data-drop-list><div class="section-head"><h2>Gemeinsame Stückliste</h2>${button("Reserve einfügen","slot-reserve","",{glyph:"plus"})}</div>
    <details class="project-folder"><summary>Inhaltsverzeichnis · ${p.includeContents===false?"deaktiviert":"aktiv"}</summary>
      <div class="actions">${button(p.includeContents===false?"Für Mappen aktivieren":"Für Mappen deaktivieren","project-contents")}
      ${button("Layout einstellen","contents-settings",p.id)}</div>
      <ol>${p.positions.map(slot=>`<li>${h(slotTitle(s,p,slot))}${slot.work?"":" (frei)"}</li>`).join("")}</ol></details>
    ${p.positions.length ? tableGrid(s,"shared-positions",[
      {id:"number",label:"Nr.",width:64,value:row=>row.i+1,cell:({slot,i})=>`<span class="drag-handle" draggable="true" data-drag-slot="${h(slot.id)}" title="Position ziehen" aria-hidden="true">⠿</span> ${i+1}`},
      {id:"work",label:"Werk",width:155,value:row=>row.title,cell:({title,slot})=>`<strong>${h(title)}</strong>${slot.work?"":"<small>Nummer bleibt frei</small>"}`},
      {id:"actions",label:"Aktionen",width:205,cell:({slot,i})=>`<div class="actions">${tool("Position "+(i+1)+" nach oben","up","slot-move",slot.id+":-1",!i)}${tool("Position "+(i+1)+" nach unten","down","slot-move",slot.id+":1",i===p.positions.length-1)}
      ${button("Ersetzen","slot-replace",slot.id,{pressed:pos?.id===slot.id})}${tool("Position "+(i+1)+" entfernen","close","slot-remove",slot.id)}</div>`},
    ],localSlots,{label:"Gemeinsame Stückliste",sortable:false,rowAttrs:({slot})=>`class="drop-row" data-drop-slot="${h(slot.id)}"`}) :
      empty("Die Stückliste ist leer","Wähle rechts ein Werk aus oder füge einen Reserveplatz ein.")}</section>${splitDivider(s,"piece-list")}
    <section class="surface stack"><h2>${pos?"Position "+(p.positions.indexOf(pos)+1)+" ersetzen":"Aus dem Archiv hinzufügen"}</h2>
      ${pos?`<p class="info">Die Positionsnummer bleibt bestehen. Zuordnungen dieser Position werden erneut geprüft.</p>${button("Ersetzen abbrechen","slot-replace","")}`:""}
      ${search("Werke im Archiv suchen","pieceQuery",s.forms.pieceQuery,"Titel oder Komponist …")}
      ${button("Alle Filter","piece-filters","",{pressed:!!s.forms.pieceFilterOpen})}
      ${s.forms.pieceFilterOpen?`<div class="setting-grid">${catalogFilters(s.works,filters,"pieceFacet:",true)}</div>`:""}
      ${tableGrid(s,"piece-catalog",[
      {id:"work",label:"Werk",value:w=>w.title,width:177,cell:w=>`<strong><span class="drag-handle" draggable="true" data-drag-work="${h(w.id)}" title="In die Stückliste ziehen" aria-hidden="true">⠿</span> ${h(w.title)}</strong><small>${h(w.genre)} · ${h(w.composer)}</small>`},
      {id:"action",label:"Aktion",width:125,cell:w=>button(pos?"Übernehmen":"Hinzufügen","slot-add",w.id,{glyph:pos?"check":"plus"})},
      ],results,{label:"Aus dem Archiv hinzufügen",searchable:false,maxHeight:"51vh"})}
    </section></div>`;
}
function participants(s,p) {
  const available=availableParticipants(s,p), selected=s.forms["selectedMembers:"+p.id]||[];
  const selectedCount=available.filter(m=>selected.includes(m.id)).length;
  return `<div ${splitAttrs(s,"participants")}><section class="surface stack"><div class="section-head"><h2>Teilnehmende</h2><div class="actions">${button("Gast hinzufügen","guest-edit","",{glyph:"plus"})}${button("Alle entfernen","participant-clear","",{disabled:!p.participants.length})}</div></div>
    <p>Die reguläre Stimme wird bei der Übernahme als Projektstimme gespeichert.</p>
    ${tableGrid(s,"participants",[
      {id:"name",label:"Name",value:m=>m.name,width:130},
      {id:"voice",label:"Projektstimme",value:m=>voices[m.voice]?.name||"",facet:true,width:138,cell:m=>h(voices[m.voice]?.name)+`<small>${h(m.notation)}</small>`},
      {id:"role",label:"Musikalische Funktion",value:m=>m.role||"–",width:115},
      {id:"actions",label:"Aktionen",width:145,cell:m=>button("Bearbeiten","participant-edit",m.id)+tool("Teilnehmenden entfernen","close","participant-remove",m.id)},
    ],p.participants,{label:"Teilnehmende im Projekt"})}
    ${p.participants.length?"":empty("Noch keine Teilnehmenden","Wähle Mitglieder aus oder füge einen Gast hinzu.")}</section>${splitDivider(s,"participants")}
    <section class="surface stack"><h2>Mitglieder übernehmen</h2>${search("Mitglied suchen","memberQuery",s.forms.memberQuery)}
      ${select("Gruppe","memberGroup:"+p.id,[["","Ganzes Orchester · alle Aktiven"],...orchestraNames(s).map(x=>[x,x])],s.forms["memberGroup:"+p.id]||"")}
      <div class="actions">
      ${button(selectedCount&&selectedCount===available.length?"Auswahl aufheben":"Alle auswählen","participant-select-all","",{disabled:!available.length})}
      ${button("Auswahl übernehmen","participant-selected","",{disabled:!selectedCount})}
      ${button("Alle übernehmen","participant-all","",{disabled:!available.length,glyph:"plus"})}</div>
      ${tableGrid(s,"candidate-members",[
      {id:"select",label:"Auswahl",width:58,cell:m=>`<input type="checkbox" ${attr("participant-select",m.id)} aria-label="${h(m.name)} auswählen" ${selected.includes(m.id)?"checked":""}>`},
      {id:"name",label:"Mitglied",value:m=>m.name,width:128,cell:m=>`<strong>${h(m.name)}</strong><small>${h(voices[m.voice]?.name)}</small>`},
      {id:"action",label:"Aktion",width:105,cell:m=>button("Übernehmen","participant-add",m.id)},
      ],available,{label:"Verfügbare Mitglieder",searchable:false,maxHeight:"46vh"})}</section></div>`;
}
const isOpen=(s,p,slot,member)=>["Fehlt","Unvereinbar"].includes(resolve(p,slot,member,s.works).state);
export const matrixColumnSize=s=>s.mode==="Experte"?9:s.mode==="Einfach"?4:6;
export const matrixRowSize=20;
export function matrixRows(s,p){
  const q=normalized(s.matrixQuery);
  return p.positions.filter(slot=>slot.id===s.matrixPinned||((!q||normalized(slotTitle(s,p,slot)).includes(q))&&
    (!s.matrixMissing||p.participants.some(m=>isOpen(s,p,slot,m)))));
}
export function matrix(s,p,generated) {
  const members=p.participants, rows=matrixRows(s,p);
  const rowSize=matrixRowSize,colSize=matrixColumnSize(s);
  const row=Math.min(s.matrixPage||0,Math.max(0,Math.ceil(rows.length/rowSize)-1));
  const col=Math.min(s.matrixCol||0, Math.max(0,Math.ceil(members.length/colSize)-1));
  const visibleMembers=members.slice(col*colSize,(col+1)*colSize);
  const selected=s.matrixCell?.split(":") || [];
  const slot=p.positions.find(slot=>slot.id===selected[0]), person=members.find(m=>m.id===selected[1]);
  const effective = slot && person ? resolve(p,slot,person,s.works) : null;
  const edit = effective?.work ? matrixPanel(s,p,slot,person,effective) : "";
  return `<p class="simple-guide info">Wähle eine Zelle, um die Stimme und ihre Ausgabe zu prüfen. Filtere nach offenen Zuordnungen, um fehlende Noten zu ergänzen.</p>
    <div class="toolbar">${search("Position suchen","matrixQuery",s.matrixQuery)}
      ${button("Nur offene Zuordnungen","matrix-missing","",{pressed:s.matrixMissing})}
      ${select("Zu Person springen","matrixPerson",[["","Person wählen"],...members.map(m=>[m.id,m.name])],s.matrixPerson||"")}
      ${s.matrixFromPreflight?link("Zur Vorprüfung","projekte/"+p.id+"/ausgabe","left","btn"):""}
      ${button(s.matrixBatchMode?"Mehrfachauswahl beenden":"Mehrfachauswahl","matrix-multiselect","",{pressed:!!s.matrixBatchMode})}
      ${s.matrixBatch?.length?`<span class="chip">${s.matrixBatch.length} gewählt</span>${button("Gemeinsam zuordnen","matrix-batch","",{disabled:s.matrixBatch.length<2})}`:""}
    </div>
    <div class="${edit?"split":""}"><section class="stack" aria-label="Zuordnungsmatrix">
    ${rows.length && members.length ? `<div class="matrix-wrap" data-scroll="matrix-${h(p.id)}" tabindex="0" role="region" aria-label="Gemeinsame Positionen und persönliche Zuordnungen"><table class="matrix"><thead><tr><th scope="col">Position / Werk</th>
      ${visibleMembers.map(m=>`<th scope="col">${h(m.name)}<small>${h(voices[m.voice].name)}</small></th>`).join("")}</tr></thead>
      <tbody>${rows.slice(row*rowSize,(row+1)*rowSize).map(slot=>{
        const outside=s.matrixMissing?members.find(m=>!visibleMembers.includes(m)&&isOpen(s,p,slot,m)):null;
        return `<tr><th scope="row">${p.positions.indexOf(slot)+1}. ${h(slotTitle(s,p,slot))}
        ${outside?button("Offen: "+outside.name,"matrix-cell-jump",slot.id+":"+outside.id):""}
        ${slot.id===s.matrixPinned?'<small>Gezielt geöffnet · außerhalb des Filters</small>':""}</th>
      ${visibleMembers.map(m=>{
        const v=resolve(p,slot,m,s.works), key=slot.id+":"+m.id;
        return `<td><button ${attr("matrix-cell",key)} data-state="${h(v.state)}" aria-pressed="${s.matrixBatchMode?s.matrixBatch?.includes(key)||false:key===s.matrixCell}" title="${h(m.name+" · "+v.state+" · "+v.source)}" ${v.state==="Reserve"?"disabled":""}>${v.state==="Bereit"?"✓ "+h(voices[v.voice].name):v.state==="Reserve"?"Reserve":"! "+h(v.state)}</button></td>`;
      }).join("")}</tr>`;}).join("")}</tbody></table></div>` : empty("Keine passenden Zuordnungen",members.length?"Ändere den Filter oder füge Werke hinzu.":"Übernimm zuerst Teilnehmende.")}
    <div class="inline">${tool("Vorherige Positionsgruppe","left","matrix-page","-1",row===0)}<span>Positionen ${rows.length?row*rowSize+1:0}–${Math.min((row+1)*rowSize,rows.length)} / ${rows.length}</span>${tool("Nächste Positionsgruppe","right","matrix-page","1",(row+1)*rowSize>=rows.length)}
    ${tool("Vorherige Personengruppe","left","matrix-col","-1",col===0)}<span>Personen ${members.length?col*colSize+1:0}–${Math.min((col+1)*colSize,members.length)} / ${members.length}</span>${tool("Nächste Personengruppe","right","matrix-col","1",(col+1)*colSize>=members.length)}</div></section>
    ${edit}</div>`;
}
function matrixPanel(s,p,slot,person,v) {
  const d=s.forms["cell:"+s.matrixCell] || {voice:v.voice,notation:v.notation};
  const compatible=editions(Number(d.voice)).includes(d.notation) && voices[d.voice]?.family===voices[person.voice]?.family;
  const draftChanged=Number(d.voice)!==v.voice || d.notation!==v.notation;
  const candidate=s.queue.find(q=>{
    const f=fixtures[q.pdf];
    return q.work===slot.work&&(q.truth??q.voice)===v.voice&&q.role!=="Partitur"&&f&&!f.score&&!f.scoreMixed&&!f.combined&&!f.broken&&
      !["Freigegeben","Dublette ignoriert"].includes(q.status);
  });
  const key="matrix-"+slot.id+"-"+person.id;
  return `<section class="surface stack matrix-panel"><h2>${h(person.name)}</h2><p>${h(slotTitle(s,p,slot))} · Position ${p.positions.indexOf(slot)+1}</p>
    <div class="inline">${status(v.state)}<span class="chip">${h(v.source)}</span></div>
    ${voiceSelect("cellVoice",d.voice,"Abweichende Stimme")}${d.notation?notationSelect("cellNotation",Number(d.voice),d.notation):select("Ausgabe / Notation","cellNotation",[["","Notation auswählen"],...editions(Number(d.voice)).map(n=>[n,n])],"")}
    ${!compatible ? '<p class="warning-box">Diese Stimme oder Notation passt zum gespeicherten Instrument nicht. Wähle eine Ausgabe innerhalb derselben Instrumentenfamilie.</p>':""}
    <div class="actions">${button("Übernehmen","matrix-save","",{kind:"primary",disabled:!compatible||!draftChanged})}${button("Projektstimme übernehmen","matrix-inherit","",{disabled:!p.overrides[s.matrixCell]&&!draftChanged})}</div>
    ${v.state==="Fehlt" ? `<div class="stack"><p>Es fehlt eine bestätigte Stimme für diese Besetzung.</p>${button(candidate?"Passenden Eingang prüfen":"Im Archiv suchen","matrix-recover",candidate?.id||slot.work,{glyph:candidate?"inbox":"search"})}</div>` : ""}
    ${v.pdf ? viewer(v.pdf,key,s,{label:"Bestätigte Demo-Ausgabe",total:fixtures[v.pdf].pages,expanded:s.expanded===key}) : ""}</section>`;
}
function selection(s,p,personId) {
  const state=s.forms["output:"+p.id] || {};
  const person=participant(p,personId??state.person);
  const kind=!state.kind||p.noScores&&state.kind==="Dirigiermappe"?"Persönliche Mappe":state.kind;
  const all=kind==="Alle Teilnehmenden";
  const allowed=p.positions.filter(slot=>slot.work);
  const slots=kind==="Auszug" ? allowed.filter(slot=>(state.slots || []).includes(slot.id)) : allowed;
  const score=kind==="Dirigiermappe";
  const conductor=score?p.conductor:person;
  const assignments=conductor && kind!=="Inhaltsverzeichnis" ? slots.map(slot=>{
    const v=score?resolveScore(p,slot,s.works):resolve(p,slot,person,s.works);
    const base=score?{...v,pdf:v.edition?.pdf,revision:v.edition?.revision,notation:v.edition?.type,scoreEdition:v.edition?.id}:v;
    return {...base,position:p.positions.indexOf(slot)+1,slot:slot.id};
  }) : [];
  const missing=assignments.filter(a=>!["Bereit","Nicht vorgesehen"].includes(a.state));
  const scaled=score && state.format!=="Lese-PDF" && ((state.layout&&state.layout!=="Partitur · Originalformat")||
    (state.profile?.paper&&state.profile.paper!=="layout"));
  return {state,kind,person:conductor,allowed,slots,assignments,missing,score,scaled,all};
}
export function makeOutput(s,p,personId) {
  const sel=selection(s,p,personId);
  const {state,person,slots,assignments,missing,score,scaled}=sel;
  const kind=sel.all?"Persönliche Mappe":sel.kind;
  if (kind!=="Inhaltsverzeichnis" && (!person || !slots.length || (missing.length && !state.ack))) return null;
  if(scaled&&!state.scaleAck)return null;
  if(score&&assignments.some(a=>a.state==="Unvereinbar"))return null;
  const contents=p.positions.map((slot,i)=>({number:i+1,title:slotTitle(s,p,slot),reserve:!slot.work}));
  const output={id:id(),project:p.id, title:p.title, revision:p.revision, kind, person:person?.name||"",
    personId:person?.id, projectType:p.type, defaultVoice:score?undefined:person?.voice, layout:state.layout||(score?scoreLayouts[0]:s.layout), margin:Number(state.margin??14), score, duplex:!!state.duplex,
    format:state.format||"Druck-PDF", cover:!!state.cover, includeContents:p.includeContents!==false, contents, contentsLayout:contentsOptions(p.contentsLayout),
    assignments:assignments.map(a=>({position:a.position,slot:a.slot,title:a.work.title,pdf:a.pdf,state:a.state,
      voice:a.voice, notation:a.notation, edition:a.revision, scoreEdition:a.scoreEdition, source:a.source, work:a.work.id, hashKey:a.pdf })),
    created:new Date().toISOString(), profile:state.profile?printProfile(state.profile):undefined};
  return outputPages(output).some(sheet=>sheet.invalid)?null:output;
}
export function outputPages(snapshot, only=null) {
  const groups=[];
  const auxiliary=(key,title,p)=>({title,auxiliary:true,pages:[{...p,logical:{key,title,page:1,auxiliary:true},placement:snapshot.placements?.[key]}]});
  if(snapshot.cover && snapshot.kind==="Persönliche Mappe") groups.push(auxiliary("cover:0","Deckblatt",textPage(snapshot.title,[snapshot.person])));
  if(snapshot.kind==="Inhaltsverzeichnis" || snapshot.kind!=="Auszug"&&snapshot.includeContents!==false) {
    if(snapshot.contentsLayout){
      for(const page of contentsPages(snapshot,groups.length))groups.push(auxiliary(page.key,"Inhaltsverzeichnis",page));
    }else{
      for(let i=0;i<snapshot.contents.length || i===0;i+=40) groups.push(auxiliary("contents:"+i,"Inhaltsverzeichnis",textPage("Inhaltsverzeichnis",
        snapshot.contents.slice(i,i+40).map(row=>row.number+".   "+row.title+(row.reserve?" (frei)":"")))));
    }
  }
  for(const a of snapshot.assignments) {
    if(a.state==="Nicht vorgesehen")continue;
    const pages=a.pdf ? Array.from({length:fixtures[a.pdf].pages},(_,i)=>{
      const key=a.slot+":"+i, raw=source(a.pdf,i+1,a.title);
      return {...raw,logical:{key,page:i+1,slot:a.slot,title:a.title,work:a.work,pdf:a.pdf,voice:a.voice,notation:a.notation},
        placement:snapshot.placements?.[key]};
    }) :
      [textPage("Noten fehlen",[a.title,snapshot.person])];
    groups.push({title:a.title,slot:a.slot,pages,score:snapshot.score&&Boolean(a.pdf)});
  }
  let number=0;
  for(const group of groups)for(const p of group.pages)p.logicalNumber=++number;
  const selection=only?groups.filter(group=>group.slot===only):groups;
  if(snapshot.format==="Lese-PDF")return selection.flatMap(group=>group.pages.map(p=>({...p,title:group.title,label:p.outputPaper?(p.columns===2?"Zweispaltig":"Einspaltig"):"Originalformat",inputs:1,invalid:p.contentsInvalid})));
  const pages=printPlan(selection,snapshot.layout,Math.max(0,Math.min(40,snapshot.margin)),snapshot.profile);
  if(!(snapshot.duplex||snapshot.layout.startsWith("Duplex")||snapshot.layout==="A5 · gefalztes Heft"))return pages;
  const duplex=[];
  for(const p of pages){
    const previous=duplex.at(-1);
    if(duplex.length%2&&(p.duplexBreakBefore||previous.width!==p.width||previous.height!==p.height))
      duplex.push({...previous,title:"Leere Rückseite beim Formatwechsel",label:"Leerseite",inputs:0,logical:[],items:[],invalid:false,ops:""});
    duplex.push(p);
  }
  if(duplex.length%2)duplex.push({...duplex.at(-1),title:"Leere Rückseite",label:"Leerseite",inputs:0,logical:[],items:[],invalid:false,ops:""});
  return duplex.map((p,i)=>({...p,sheet:Math.floor(i/2)+1,label:p.label+" · "+(i%2?"Rückseite":"Vorderseite")}));
}
function printDemoSnapshot(s) {
  return {title:"Gemischte Testausgabe",projectType:"Konzertmappe",kind:"Auszug",defaultVoice:0,format:"Druck-PDF",layout:s.forms.printLayout||"Gemischt",margin:Number(s.forms.printMargin||14),profile:s.forms.printDemoProfile,
    assignments:[
      {slot:"a",title:"Alpenfanfare",pdf:"native",work:"w1",voice:0},{slot:"b",title:"Bergwärts",pdf:"a4",work:"w3",voice:0},
      {slot:"c",title:"Der letzte Walzer",pdf:"a5",work:"w5",voice:0},{slot:"d",title:"Kleine Märsche",pdf:"booklet",work:"w12",voice:0},
    ],contents:[]};
}
export function printProfileFields(settings) {
  const p=printProfile(settings||{});
  const edgeNames={left:"Links",right:"Rechts",top:"Oben",bottom:"Unten"};
  const mm=(label,key,min=0,max=100)=>input(label,key,p[key],{type:"number",min,max,step:.1});
  return `${select("Papierformat", "paper",paperKinds,p.paper)}
    <div class="setting-grid">${mm("Sonderformat Breite (mm)","width",60,650)}${mm("Sonderformat Höhe (mm)","height",60,650)}</div>
    <p>Breite und Höhe gelten bei Sonderformat. Die Ränder beziehen sich auf die einzelne Notenseite nach Deckblatt und Inhaltsverzeichnis.</p>
    ${[["odd","Ungerade Seiten"],["even","Gerade Seiten"]].map(([key,title])=>
      `<fieldset class="setting-grid"><legend>${title} · Ränder in mm</legend>
      ${Object.entries(edgeNames).map(([edge,name])=>mm(name,key+edge)).join("")}</fieldset>`).join("")}
    <div class="setting-grid">${select("Bindekante","binding",printEdges,p.binding)}${mm("Zusätzlicher Sperrstreifen (mm)","clearance")}
    ${select("Bindekante auf geraden Seiten","mirror",[[false,"Gleich lassen"],[true,"Gegenüberliegende Kante"]],p.mirror)}</div>`;
}
function boxStyle(rect,sheet,offset={x:0,y:0}){
  return `left:${(rect.x-offset.x)*100/(offset.width||sheet.width)}%;top:${((offset.y+(offset.height||sheet.height))-rect.y-rect.height)*100/(offset.height||sheet.height)}%;width:${rect.width*100/(offset.width||sheet.width)}%;height:${rect.height*100/(offset.height||sheet.height)}%`;
}
function printOverlay(sheet,key,selected) {
  return `<div class="print-overlay" data-print-width="${sheet.width}" data-print-height="${sheet.height}">
    ${(sheet.items||[]).map(item=>`<div class="print-slot-guide" style="${boxStyle(item.slot,sheet)}">
      ${item.area?`<span class="print-safe" style="${boxStyle(item.area,sheet,item.slot)}" title="Druckfläche"></span>`:""}
    </div>`).join("")}
    ${(sheet.items||[]).filter(item=>item.box&&item.logical).map(item=>
      `<button type="button" class="print-position" style="${boxStyle(item.box,sheet)}" ${item.logical.key===selected?`data-print-drag="${h(key)}"`:attr("print-select",key+":"+item.logical.key)}
        data-logical="${h(item.logical.key)}" data-free-x="${item.freeX}" data-free-y="${item.freeY}"
        data-anchor-x="${item.anchorX}" data-anchor-y="${item.anchorY}" aria-label="${item.logical.key===selected?"Inhalt verschieben · Pfeiltasten oder ziehen":h(item.logical.title)+" auswählen"}"><span aria-hidden="true">✥</span></button>`).join("")}
  </div>`;
}
function placementRange(label,key,value,min,max,unit=""){
  const step=key.endsWith("rotation")?2:1;
  return `<div class="range print-range"><label><span>${h(label)}</span><input type="range" min="${min}" max="${max}" step="${step}" data-key="${h(key)}" value="${value}"></label>
    <label class="print-exact"><input aria-label="${h(label)} genau eingeben" type="number" min="${min}" max="${max}" step=".1" data-key="${h(key.replace("printPlacement:","printExact:"))}" value="${value}"><span>${h(unit)}</span></label></div>`;
}
function preview(s,generated,snapshot,key,only=null,physical="",downloadLabel="") {
  const editor=s.forms.printEdits?.[key];
  const draft=Boolean(editor&&snapshot.format==="Druck-PDF"&&!physical);
  const model=draft?{...snapshot,placements:editor.placements,profile:editor.profile}:snapshot;
  const historical=outputPages(model,only);
  const pages=physical?historical.filter(p=>p.sheet===Number(physical)):historical;
  if(!pages.length) return empty("Keine Seiten","Wähle einen Auszug oder korrigiere die Vorprüfung.");
  const selectedSheet=draft&&editor.follow?pages.findIndex(p=>p.logical?.some(n=>n.key===editor.logical)):-1;
  const number=selectedSheet>=0?selectedSheet+1:Math.min(s.pages[key]?.page||1,pages.length);
  Object.assign(s.pages[key]||={},{page:number,numPages:pages.length});
  const invalid=historical.some(sheet=>sheet.invalid);
  generated[key]={bytes:encode(pages),downloadable:!invalid};
  const sheet=pages[number-1], scale=pt=>Math.round(ptToMm(pt)*10)/10;
  const choices=sheet.logical||[];
  const note=choices.find(l=>l.key===editor?.logical)||choices[0];
  const placement=editor?.placements[note?.key]||{};
  const selectedPlacement=sheet.items?.find(item=>item.logical?.key===note?.key);
  const controlKey="printPlacement:"+key+":"+note?.key+":";
  const angle=Number(placement.rotation)||0;
  const displayAngle=Math.abs(angle)<=180?angle:((angle+180)%360+360)%360-180;
  const singlePaper=placement.profile?.paper||placement.paper||(placement.a4?"a4":"layout");
  const projectType=snapshot.projectType||s.projects.find(p=>p.id===snapshot.project)?.type;
  const musicalRole=snapshot.score?"Dirigat":voices[note?.voice??snapshot.defaultVoice??snapshot.assignments[0]?.voice]?.name;
  const review=note?.pdf&&s.queue.find(q=>{
    const draft=s.drafts[q.id];
    return (q.work===note.work&&q.status==="Freigegeben"&&(q.pdf===note.pdf||draft?.wholePublication?.key===note.pdf))||
      draft?.regionRevisions?.some(revision=>revision.assets.some(asset=>asset.published?.pdf===note.pdf));
  });
  const controls=snapshot.format==="Druck-PDF"&&!physical ? draft?`<section class="info stack">
      <strong>Noten auf dem Papier platzieren · Entwurf</strong>
      ${note?`<p><strong>${h(note.title)}</strong>${note.auxiliary?"":" · Notenseite "+note.page}${choices.length>1?" · Andere Fläche im Bogen anklicken":""}</p>`:"<p>Diese leere Rückseite hat keinen platzierbaren Inhalt.</p>"}
      ${button("Ausgabeformat und Ränder …","print-profile",key,{glyph:"settings"})}
      ${note?`${select(note.auxiliary?"Papier für diese Seite":"Papier für diese Notenseite",controlKey+"paper",paperKinds,singlePaper)}
      ${singlePaper==="custom"?`<div class="setting-grid">${input("Breite (mm)",controlKey+"width",placement.profile?.width??placement.width??170,{type:"number",min:60,max:650,step:.1})}
      ${input("Höhe (mm)",controlKey+"height",placement.profile?.height??placement.height??120,{type:"number",min:60,max:650,step:.1})}</div>`:""}
      ${button("Seitenformat und Ränder …","print-page-profile",key+":"+note.key,{glyph:"settings"})}
      ${placement.profile?`<small>Diese Seite verwendet eigene Ränder.</small>`:""}
      ${placementRange(note.auxiliary?"Größe":"Notengröße",controlKey+"scale",placement.scale||100,25,300," %")}
      ${placementRange("Drehung",controlKey+"rotation",displayAngle,-180,180,"°")}
      ${placementRange("Waagerechte Position",controlKey+"anchorX",placement.anchorX??50,0,100," %")}
      ${placementRange("Senkrechte Position",controlKey+"anchorY",placement.anchorY??50,0,100," %")}
      <small>Position im freien Platz: 0 % liegt links oder oben, 100 % rechts oder unten. Ohne freien Platz bleibt die Position gleich.</small>
      <small>${placement.sizeBasis==="native"?`100 % entspricht der Originalgröße. Effektiv ${Math.round((selectedPlacement?.zoom||0)*1000)/10} % innerhalb der Druckfläche.`:"Beim Ändern der Größe entsprechen 100 % der Originalgröße."}</small>
      ${button("Seite zurücksetzen","print-reset",key+":"+note.key,{disabled:!editor.placements[note.key]})}
      ${selectedPlacement?.box?`<small>Position ab Papierkante · X ${scale(selectedPlacement.box.x)} mm · Y ${scale(sheet.height-selectedPlacement.box.y-selectedPlacement.box.height)} mm</small>`:""}
      ${selectedPlacement?.number?`<small>Logische Seite ${selectedPlacement.number} · ${selectedPlacement.number%2?"ungerader":"gerader"} Rand</small>`:""}
      <small>Ein anderes Papierformat kann die Duplex-Zuordnung ändern.</small>`:""}
      ${invalid?'<p class="warning-box">Ränder und Sperrstreifen lassen mindestens eine Druckfläche zu klein. Verkleinere die Ränder oder verwende größeres Papier.</p>':""}
      <div class="actions">${review?button("Notenausschnitt in der Quelle prüfen","print-to-scan",review.id):
        note?.work?button("Werk zur Bearbeitung öffnen","print-to-work",note.work):""}</div>
      <div class="actions">${snapshot.id?button("Als neue Ausgabe speichern","print-edit-save",key,{kind:"primary",disabled:invalid}):""}${button("Entwurf schließen","print-edit-close",key)}</div></section>`:
      `<div class="actions">${button("Blatt bearbeiten","print-edit-open",key,{glyph:"settings"})}
      ${review?button("Scanaufbereitung öffnen","print-to-scan",review.id,{glyph:"layers"}):
        note?.work?button("Werk zur Bearbeitung öffnen","print-to-work",note.work,{glyph:"settings"}):""}</div>`:"";
  return `<section class="surface stack print-review"><div class="section-head"><div><h2>${snapshot.format==="Lese-PDF"?"Lesefassung":"Bogenvorschau"}</h2>
    <p><strong>${h([projectType,snapshot.title,snapshot.kind,snapshot.person,musicalRole].filter(Boolean).join(" · "))}</strong></p>
    <p>${h(sheet.title)} · ${h(sheet.label)} · ${scale(sheet.width)} × ${scale(sheet.height)} mm · ${sheet.inputs} logische Seite(n)</p></div>
    ${button(draft?"Entwurf herunterladen":downloadLabel||"PDF herunterladen","download-generated",key,{glyph:"export",disabled:invalid})}</div>
    ${draft?"":controls}
    <div class="toolbar" style="margin-bottom:0">${input("Seite aufrufen","sheetPage:"+key,number,{type:"number",min:1,max:pages.length,step:1})}
    <span class="chip">${pages.length} PDF-Seiten</span>${sheet.sheet?`<span class="chip">${only?"Bogen im Ausschnitt":"Physischer Bogen"} ${sheet.sheet}</span>`:""}</div>
    <div class="sheet-nav" data-scroll="sheet-nav-${h(key)}" aria-label="Druckseiten">${pages.map((page,i)=>({page,i})).map(({page,i})=>button((i+1)+" · "+page.label,"pdf-page",key+":"+(i+1),{pressed:i+1===number})).join("")}</div>
    <div class="print-workbench ${draft?"with-editor":""}">
      ${viewer(key,key,s,{label:snapshot.format,total:pages.length,expanded:s.expanded===key,canRotate:!draft,overlay:draft?printOverlay(sheet,key,note?.key):"",footer:snapshot.format==="Lese-PDF"?"Originalabmessungen der Noten":draft?"Grüne Linie: Druckfläche · orange: gesperrt · Notenrahmen ziehen":"Weiße Fläche: physische Druckseite"})}
      ${draft?controls:""}
    </div></section>`;
}
function preflight(s,p,generated) {
  const sel=selection(s,p), {state,kind,person,allowed,score,scaled,all}=sel;
  const assignments=all?p.participants.flatMap(member=>selection(s,p,member.id).assignments.map(a=>({...a,person:member.name,personId:member.id}))):
    sel.assignments.map(a=>({...a,personId:person?.id}));
  const missing=assignments.filter(a=>!["Bereit","Nicht vorgesehen"].includes(a.state));
  const incompatible=score&&assignments.some(a=>a.state==="Unvereinbar");
  const output=s.exports.find(o=>o.id===s.forms.outputPreview && o.project===p.id);
  const controls=`<section class="surface stack"><h2>Ausgabe vorbereiten</h2><p>Die Vorprüfung verwendet dieselbe Auflösung wie die Matrix.</p>
    ${select("Umfang","output:kind",["Persönliche Mappe","Alle Teilnehmenden","Auszug","Inhaltsverzeichnis",...p.noScores?[]:["Dirigiermappe"]].map(x=>[x,x]),kind)}
    ${score?`<p>Dirigat: <strong>${h(p.conductor?.name||"Noch nicht zugewiesen")}</strong> · gemeinsame Stückliste</p>${!p.conductor?link("Dirigat zuweisen","projekte/"+p.id+"/partituren","left","btn"):""}`:
      all?`<p>${p.participants.length} Teilnehmende · eine vollständige PDF je Person im ZIP</p>`:kind!=="Inhaltsverzeichnis"?select("Teilnehmende Person","output:person",p.participants.map(m=>[m.id,m.name]),person?.id):""}
    ${kind==="Auszug"?`<div class="table-wrap compact-stack" style="max-height:180px">${allowed.map(slot=>`<label class="inline"><input type="checkbox" ${attr("output-slot",slot.id)} ${sel.slots.includes(slot)?"checked":""}> ${p.positions.indexOf(slot)+1}. ${h(slotTitle(s,p,slot))}</label>`).join("")}</div>`:""}
    ${select("PDF-Typ","output:format",["Druck-PDF","Lese-PDF"].map(x=>[x,x]),state.format||"Druck-PDF")}
    ${state.format!=="Lese-PDF" ? select("Layout","output:layout",score?scoreLayouts.map(x=>[x,x]):[...presets.map(x=>[x,x]),...s.printTemplates.map(t=>["template:"+t.id,t.name])],score?(state.layout||scoreLayouts[0]):state.template||state.layout||s.layout):""}
    ${state.format!=="Lese-PDF"?button("Papier und Ränder …","print-profile","output",{glyph:"settings"}):""}
    ${state.profile&&state.format!=="Lese-PDF"?`<small>${h(paperKinds.find(([key])=>key===state.profile.paper)?.[1])} · Ränder für gerade und ungerade Seiten eingestellt</small>`:""}
    ${score&&state.format!=="Lese-PDF"?`<label class="inline"><input type="checkbox" ${attr("output-duplex")} ${state.duplex?"checked":""}> Duplex mit Vorder- und Rückseiten</label>`:""}
    ${scaled?`<p class="warning-box">Das gewählte Zielformat kann Partituren verkleinern. Prüfe Lesbarkeit und Papierformat in der Bogenvorschau.</p>
      <label class="inline"><input type="checkbox" ${attr("score-scale-ack")} ${state.scaleAck?"checked":""}> Abweichendes Papierformat bewusst verwenden</label>`:""}
    ${kind==="Persönliche Mappe"||all?`<label class="inline"><input type="checkbox" ${attr("output-cover")} ${state.cover?"checked":""}> Persönliches Deckblatt</label>`:""}
    ${button(all?"Projekt-ZIP erzeugen":"Demo-PDF erzeugen","output-create","",{kind:"primary",glyph:"export",disabled:incompatible||(scaled&&!state.scaleAck)||(kind!=="Inhaltsverzeichnis" && (!person || !assignments.length || missing.length&&!state.ack))})}
    </section>`;
  return `<div ${splitAttrs(s,"preflight")}><section class="surface stack"><div class="section-head"><h2>Vorprüfung</h2>${status(missing.length?missing.length+" fehlende Zuordnung(en)":"Keine offene Zuordnung",missing.length?"warn":"good")}</div>
    ${kind==="Inhaltsverzeichnis"?`<p>${p.positions.length} Positionen einschließlich Reserveplätzen. Keine Notenseiten.</p>`:
      `<p>${assignments.length} angeforderte ${all?"Zuordnungen":"Positionen"}. ${all&&missing.length&&!s.forms["all-preflight:"+p.id]?"Die Tabelle zeigt die offenen Fälle.":"Reserveplätze bleiben in der Stückliste sichtbar."}</p>
      ${tableGrid(s,"preflight",[
      {id:"work",label:"Nr. / Werk",value:a=>a.work.title,width:170,cell:a=>a.position+". "+h(a.work.title)+(a.person?`<small>${h(a.person)}</small>`:"")},
      {id:"edition",label:"Effektive Ausgabe",value:a=>score?(a.notation||"Partitur erforderlich"):voices[a.voice]?.name||"",
        cell:a=>h(score?(a.notation||(a.state==="Nicht vorgesehen"?"Keine Partitur vorgesehen":"Partitur erforderlich")):voices[a.voice]?.name)+`<small>${h(score?a.source:a.notation)}</small>`,width:185},
      {id:"status",label:"Status",value:a=>a.state,facet:true,width:100,cell:a=>status(a.state)},
        ...score?[]:[{id:"correct",label:"Korrektur",width:145,cell:a=>missing.includes(a)?button("Zuordnung öffnen","preflight-cell",a.slot+":"+a.personId):""}],
      ],all&&missing.length&&!s.forms["all-preflight:"+p.id]?missing:assignments,{label:"Vorprüfung",maxHeight:"46vh"})}
      ${all&&missing.length?button(s.forms["all-preflight:"+p.id]?"Nur offene anzeigen":"Alle Zuordnungen anzeigen","preflight-all"):""}`}
    ${incompatible?`<p class="warning-box">Eine explizite Ausgabe ist unvereinbar. Korrigiere zuerst die betroffene Partiturwahl.</p>${link("Projektpartituren","projekte/"+p.id+"/partituren","left","btn")}`:""}
    ${missing.length&&!incompatible ? `<p class="warning-box">Für jede offene Position wird eine Platzhalterseite erzeugt.</p>
      <label class="inline"><input type="checkbox" ${attr("output-ack")} ${state.ack?"checked":""}> Fehlende Noten für diese Auswahl bewusst übernehmen</label>
      ${score?link("Projektpartituren prüfen","projekte/"+p.id+"/partituren","left","btn"):button("Offene Zuordnungen korrigieren","to-missing","",{glyph:"left"})}`:""}</section>${splitDivider(s,"preflight")}${controls}</div>
    ${output?`<div style="margin-top:12px">${preview(s,generated,output,"current-"+output.id)}</div>`:""}`;
}
export function exportView(s,generated,route) {
  const selected=s.exports.find(o=>o.id===s.forms.historyId);
  if(route[1]==="druckvorschau") {
    return heading("Ausgaben","Druckvorschau","Gemischtes Prüfbeispiel mit tatsächlicher PDF-Ausgabe.",link("Zum Exportverlauf","ausgaben","left","btn"))+
      `<div class="toolbar">${select("Layout","printLayout",presets.map(x=>[x,x]),s.forms.printLayout||"Gemischt")}
      ${select("Rand","printMargin",[["8","8 pt"],["14","14 pt"],["22","22 pt"],["36","36 pt"]],s.forms.printMargin||"14")}
      ${button("Papier und Ränder …","print-profile","demo",{glyph:"settings"})}
      <span class="chip">Ganze A3-Originale bleiben erhalten</span><span class="chip">A4-Paare nur innerhalb eines Werks</span></div>`+
      preview(s,generated,printDemoSnapshot(s),"print-demo");
  }
  const mode=s.forms.historyMode||(s.forms.historySheet?"sheet":s.forms.historySlot?"work":"complete");
  const exact=mode==="work"?selected?.assignments.find(a=>a.slot===s.forms.historySlot):null;
  const historical=selected?.format==="Druck-PDF"?outputPages(selected):[];
  const sheets=[...new Set(historical.map(p=>p.sheet).filter(Boolean))];
  const physical=mode==="sheet"?s.forms.historySheet||"":"";
  const needsSelection=(mode==="sheet"&&!physical)||(mode==="work"&&!exact);
  const alternatives=exact?.scoreEdition?s.works.find(w=>w.id===exact.work)?.scores?.filter(e=>e.confirmed&&e.id!==exact.scoreEdition)||[]:[];
  const candidate=alternatives.find(e=>e.id===s.forms.historyReplacement);
  return heading("PDF-Bibliothek","Ausgaben","Gespeicherte Lese- und Druckfassungen sowie gezielte Nachdrucke.",
    link("Druckvorschau","ausgaben/druckvorschau","print","btn"))+
    `<div ${splitAttrs(s,"exports")}><section class="surface stack"><h2>Exportverlauf</h2>
      ${s.exports.length?tableGrid(s,"export-history",[
        {id:"project",label:"Projekt / Person",value:o=>o.title+" "+(o.person||""),width:210,
          cell:o=>`<button class="record" ${attr("history-open",o.id)}>${h(o.title)}</button><small>${h(o.person || "Gemeinsamer Inhalt")} · ${h(o.kind)}</small>`},
        {id:"format",label:"Format",value:o=>o.format,facet:true,width:105,cell:o=>h(o.format)+(o.parentOutput?"<small>Layoutvariante</small>":"")},
        {id:"date",label:"Stand",value:o=>o.created||"",width:150,cell:o=>{
          const changed=s.projects.find(p=>p.id===o.project)?.revision!==o.revision;
          return status(changed?"Historischer Stand":"Bereit",changed?"neutral":"good")+
            `<small>Revision ${o.revision}${o.created?" · "+new Date(o.created).toLocaleString("de-AT"):""}</small>`;
        }},
      ],s.exports,{label:"Exportverlauf",rowAttrs:o=>o.id===selected?.id?'class="active"':""}) : empty("Noch keine Ausgaben","Erstelle eine Ausgabe aus einem Projekt oder öffne das Nachdruckszenario.",link("Nachdruck ausprobieren","szenario/G","print","btn"))}</section>${splitDivider(s,"exports")}
      <section class="surface stack"><h2>Gezielter Nachdruck</h2>
      ${selected?`<p>${h(selected.person||"Gemeinsamer Inhalt")} · gespeicherte Revision ${selected.revision}</p>
        ${select("Nachdruckumfang","historyMode",[["complete","Gesamte gespeicherte Ausgabe"],
          ...sheets.length?[["sheet","Physischer Duplexbogen"]]:[],
          ...selected.assignments.some(a=>a.state!=="Nicht vorgesehen")?[["work","Werk-Ausschnitt"]]:[]],mode)}
        ${mode==="sheet"?select("Physischer Bogen","historySheet",[["","Bogen auswählen"],...sheets.map(i=>[i,"Bogen "+i+" · Vorder- und Rückseite"])],physical):""}
        ${physical?'<p class="info">Der Nachdruck enthält beide belichteten Seiten des exakten historischen Bogens einschließlich einer gegebenenfalls leeren Rückseite.</p>':""}
        ${mode==="work"?select("Ausschnitt","historySlot",[["","Werk auswählen"],...selected.assignments.filter(a=>a.state!=="Nicht vorgesehen").map(a=>[a.slot,a.position+". "+a.title])],s.forms.historySlot||""):""}
        ${exact?`<p class="info">Exakter historischer Bezug · ${h(exact.notation)} · Ausgaberevision ${h(exact.edition||"–")}.</p><p>Ein Einzelausschnitt ist eine eigenständige Ausgabe. Für einen Austausch am selben Duplex-Bogen muss die Blattstruktur separat geprüft werden.</p>`:""}
        ${alternatives.length?select("Ersatzausgabe vergleichen","historyReplacement",[["","Historische Ausgabe beibehalten"],...alternatives.map(e=>[e.id,e.type+" · "+e.label])],candidate?.id):""}
        ${candidate?`<p class="warning-box">${candidate.type!==exact.notation||fixtures[candidate.pdf].format!==fixtures[exact.pdf].format||fixtures[candidate.pdf].pages!==fixtures[exact.pdf].pages?
          "Unvereinbar für den historischen Bogen: Partiturart, Format oder Seitenzahl weichen ab.":"Gleiche Geometrie, musikalische oder seitenbezogene Übereinstimmung unbestätigt."}
          Historische Vorder- und Rückseiten bleiben unverändert.</p>`:""}
        ${selected.assignments.length?"":'<p>Diese Inhaltsausgabe enthält keine einzelnen Notenblätter.</p>'}`:"<p>Wähle eine gespeicherte Ausgabe aus dem Verlauf.</p>"}</section></div>
    ${selected&&!needsSelection?`<div style="margin-top:13px">${preview(s,generated,selected,"history-"+selected.id,exact?.slot || null,physical,
      physical?"Bogen "+physical+" · beide Seiten herunterladen":exact?"Werk-Ausschnitt herunterladen":"Gesamte Ausgabe herunterladen")}</div>`:""}`;
}
export function sampleHistory(s) {
  const p=s.projects.find(p=>p.id==="summer");
  const person=p.participants.find(m=>m.id==="m1") || p.participants[0];
  const clean={...s,forms:{...s.forms,["output:"+p.id]:{person:person?.id,format:"Druck-PDF",ack:true}}};
  return makeOutput(clean,p);
}
export function updateProject(s, mutate) {
  const p=s.projects.find(p=>p.id===s.projectId);
  mutate(p);
  p.revision++;
  invalidateOutputAcknowledgement(s,p.id);
  s.forms.outputPreview="";
  return p;
}
