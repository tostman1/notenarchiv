import {fixtures, voices, editions, scenarios, id, orchestraNames, inspection, publishedPart, missingVoices, movementParent} from "./data.mjs";
import {encode, source, scanPreview, scanValues, scanRanges, tonePresets, preparedPage, notationRegions, regionBlockers, regionPoints, regionPage} from "./pdf.mjs";
import {viewer} from "./viewer.mjs";
import {archiveScores,reviewRole,regionRole,mixedRegions} from "./scores.mjs";
import {h, icon, button, tool, link, status, tabs, select, input, search, voiceSelect, notationSelect, empty, heading, normalized, duration, attr, tableGrid, splitAttrs, splitDivider} from "./ui.mjs";

const workOptions = s => [["","Werk auswählen"], ...s.works.map(w => [w.id,w.title])];
const archiveTabs = ["Stimmen", "Matrix", "Partituren", "Werk & Metadaten", "Herkunft", "Verwendung"];
const reviewTabs = ["Scanaufbereitung", "Regionen", "Zuordnung"];
const reviewStatus=q=>q.status==="Unklar"?(!q.work?"Werk nicht zugeordnet":q.role==="Unklar"?"Dokumentrolle offen":q.role==="Partitur"&&!q.scoreType?"Partiturart offen":q.voice===""?"Stimme nicht zugeordnet":"Zuordnung prüfen"):q.status;
export const openCount = s => s.queue.filter(q => !["Freigegeben","Dublette ignoriert"].includes(q.status)).length;

function task(title, detail, route, glyph, flag = "") {
  return `<a class="task-row" href="#${h(route)}">${icon(glyph)}<span class="text"><strong>${h(title)}</strong>${detail ? `<small>${h(detail)}</small>` : ""}</span>${flag}${icon("right")}</a>`;
}
export function home(s) {
  const count = openCount(s);
  const issue = s.queue.filter(q => ["Fehler","Quelle fehlt","Unterbrochen"].includes(q.status)).length;
  return heading("Arbeitsplatz", "Übersicht", "Offene Prüfungen, laufende Projekte und zuletzt geöffnete Noten.", button("Neues Projekt","new-project","",{kind:"primary",glyph:"plus"})) +
    `<div class="home-callout"><div><h2>${count ? "Noteneingang prüfen" : "Der Eingang ist auf dem aktuellen Stand"}</h2><p>${count ? count + " Dokumente warten auf Sichtung, Zuordnung oder Wiederaufnahme." : "Eine vorbereitete RAW-Quelle kann erneut indiziert werden."}</p></div>${link("Zum Eingang","eingang", "inbox","btn primary")}</div>
    <div class="home-primary">
      <section class="surface"><h2>Offene Aufgaben</h2><div class="task-list">
      ${task("Sichtprüfung und Zuordnung", "Vorlagen mit Beleg und Notenblatt vergleichen", "eingang?filter=Offen","file",status(count + " offen"))}
      ${task("Widersprüchliche Erkennung", "Unsichere Vorschläge und Dubletten", "eingang?filter=Unklar","search",status(s.queue.filter(q=>["Konflikt","Unklar","Dublette"].includes(q.status)).length + " Hinweise","warn"))}
      ${task("Verarbeitungsprobleme", "Fehlende Quelle, unlesbares PDF oder Unterbrechung", "eingang?filter=Probleme","warning",status(issue + " Probleme",issue ? "warn" : "neutral"))}
      ${task("Fehlende Stimmen", "Projektzuordnungen mit fehlendem Material", "projekte/summer/matrix?missing=1","list")}
      </div></section>
      <section class="surface"><h2>Aktive Projekte</h2><div class="task-list">${s.projects.filter(p=>!p.archived).slice(0,4).map(p=>task(p.title,p.positions.length+" Positionen · "+p.participants.length+" Personen","projekte/"+p.id,"projects",status("Aktiv"))).join("") || `<div class="panel-body"><p>Es gibt noch keine aktiven Projekte.</p></div>`}</div></section>
      <section class="surface"><h2>Zuletzt geöffnet</h2><div class="task-list">${[s.archiveId,"w3","w12"].filter((v,i,a)=>a.indexOf(v)===i).map(key=>s.works.find(w=>w.id===key)).filter(Boolean).map(w=>task(w.title,w.genre,"archiv/"+w.id,"note")).join("")}</div></section>
      <section class="surface"><h2>Arbeitsabläufe ausprobieren</h2><p style="margin-top:7px">Beispieldaten und zwölf Einstiege für die Durchsicht des Prototyps.</p><div style="margin-top:12px">${link("Szenarien öffnen","szenarien","bolt","btn")}</div></section>
    </div>`;
}
const guidedSteps=[
  ["01","Quelle prüfen","Neues Notenblatt sichten, Stimme prüfen und die Zuordnung bestätigen.","szenario/A"],
  ["02","Stückliste aufbauen","Stücke und Reserven in eine gemeinsame Reihenfolge bringen.","projekte/summer/liste"],
  ["03","Besetzung prüfen","Teilnehmende übernehmen und fehlende Stimmen in der Matrix auflösen.","projekte/summer/matrix"],
  ["04","Ausgabe vorbereiten","Besetzung und Layout prüfen und eine Fassung erzeugen.","projekte/summer/ausgabe"],
];
export function launcher(s) {
  const idx=Math.min(guidedSteps.length-1,s.forms.workflowStep||0);
  const [step,title,description,path]=guidedSteps[idx];
  const options=s.projects.filter(p=>!p.archived);
  const project=options.find(p=>p.id===s.forms.workflowProject)||options.find(p=>p.id==="summer")||options[0];
  const route=path.startsWith("projekte/")?(project?path.replace("projekte/summer","projekte/"+project.id):"projekte"):path;
  const done=s.forms.workflowDone?.[project?.id||"demo"]||[];
  return heading("Prototyp", "Workflows", "Geführte Abläufe und freie Übungen für die wichtigsten Aufgaben.")+
    `<section class="surface stack" style="margin-bottom:14px"><h2>Geführter Ablauf · Vom Eingang zur Mappe</h2>
      ${select("Projekt für den Ablauf","workflowProject",options.map(p=>[p.id,p.title]),project?.id)}
      <div class="actions">${guidedSteps.map(([n,label],i)=>button((done.includes(n)?"✓ ":n+" ")+label,"workflow-step",String(i),{pressed:idx===i})).join("")}</div>
      <p>${h(description)}</p><div class="actions">${link(title,route,"right","btn primary")}
      ${button(done.includes(step)?"Erledigt ✓":"Als erledigt markieren","workflow-done",String(project?.id||"demo")+":"+step,{pressed:done.includes(step)})}
      ${button("Zurück","workflow-step",idx-1,{disabled:idx===0})}
      ${button("Weiter","workflow-step",idx+1,{disabled:idx===guidedSteps.length-1})}</div></section>
    <h2 class="section-head">Übungen und Sonderfälle</h2>` +
    `<div class="scenario-grid">${scenarios.map(([key,title,desc])=>`<a href="#szenario/${key}" class="surface" id="szenario-${key}"><span class="eyebrow">Szenario ${key}</span><strong>${h(title)}</strong><p>${h(desc)}</p><span class="inline">Öffnen ${icon("right")}</span></a>`).join("")}</div>`;
}
export const archiveFacets=["genre","availability","duration","composer","arranger","tag","scoreFilter"];
const facetOptions=values=>[["","Alle"],...[...new Set(values.filter(Boolean))].sort((a,b)=>a.localeCompare(b,"de")).map(v=>[v,v])];
export const scoreStock=w=>w.noScore?"none":w.scores?.some(e=>e.confirmed)?"available":"missing";
export function matchingWorks(works,f){
  const query=normalized(f.query);
  return works.filter(w=>(!query||normalized([w.title,w.genre,w.tags,w.composer,w.arranger].join(" ")).includes(query)) &&
    (!f.genre||w.genre===f.genre) && (!f.availability||(f.availability==="missing")===Boolean(missingVoices(w).length)) &&
    (!f.duration||(f.duration==="short")===(duration(w.duration)<180)) &&
    (!f.composer||w.composer===f.composer) && (!f.arranger||w.arranger===f.arranger) &&
    (!f.tag||w.tags===f.tag) && (!f.scoreFilter||scoreStock(w)===f.scoreFilter));
}
export function catalogFilters(works,f,prefix="",full=false){
  return [
    select("Gattung",prefix+"genre",facetOptions(works.map(w=>w.genre)),f.genre),
    select("Bestand",prefix+"availability",[["","Alle"],["complete","Vollständig"],["missing","Teilstimmen fehlen"]],f.availability),
    ...(full?[
      select("Spieldauer",prefix+"duration",[["","Alle"],["short","Unter 3 min"],["long","Ab 3 min"]],f.duration),
      select("Komponist",prefix+"composer",facetOptions(works.map(w=>w.composer)),f.composer),
      select("Arrangeur",prefix+"arranger",facetOptions(works.map(w=>w.arranger)),f.arranger),
      select("Schlagwort",prefix+"tag",facetOptions(works.map(w=>w.tags)),f.tag),
      select("Partitur",prefix+"scoreFilter",[["","Alle"],["available","Vorhanden"],["missing","Fehlt"],["none","Keine vorgesehen"]],f.scoreFilter),
    ]:[]),
  ].join("");
}
const columnLabels={title:"Werk / Komponist",genre:"Gattung",duration:"Dauer",availability:"Bestand"};
export function archiveColumns(s){
  const all=Object.keys(columnLabels), saved=s.filter.columnOrder||[];
  return [...saved.filter(key=>all.includes(key)),...all.filter(key=>!saved.includes(key))];
}
const sortLabels={...columnLabels,title:"Werktitel",composer:"Komponist"};
export function archiveSort(s){
  const persisted=s.filter.sort==="title"?"":s.filter.sort;
  const [key,direction="asc"]=(persisted||"").split(":");
  return sortLabels[key]?{key,direction}:{key:"",direction:""};
}
function sortHeader(s,key,showDuration){
  const sort=archiveSort(s);
  const marker=sort.key===key?(sort.direction==="asc"?" ↑":" ↓"):"";
  return `<th scope="col" data-column="${key}" aria-sort="${sort.key===key?(sort.direction==="asc"?"ascending":"descending"):"none"}"
    class="${key==="duration"?"optional-col "+(showDuration?"force":""):""}">
    <button class="sort-head" draggable="true" data-drag-column="${key}" ${attr("archive-sort",key)}>${columnLabels[key]}${marker}</button>
    <button class="resize-column" type="button" aria-label="Spaltenbreite ${columnLabels[key]} ändern" data-resize-column="${key}"
      title="Ziehen oder Pfeiltasten · Doppelklick für automatische Breite"></button></th>`;
}
export function archiveRows(s) {
  const rows=matchingWorks(s.works,s.filter), {key,direction}=archiveSort(s);
  if(!key)return rows;
  const sign=direction==="desc"?-1:1;
  return rows.sort((a,b)=>sign*(key==="duration"?duration(a.duration)-duration(b.duration):
    key==="availability"?missingVoices(a).length-missingVoices(b).length:
      String(a[key]||"").localeCompare(String(b[key]||""),"de",{numeric:true})));
}
export function archiveGroups(s){
  const matches=archiveRows(s), works=new Map(s.works.map(work=>[work.id,work]));
  const filtered=Boolean(s.filter.query.trim()||archiveFacets.some(key=>s.filter[key]));
  const groups=new Map();
  for(const work of matches){
    const parent=works.get(movementParent(work));
    const root=parent||work;
    const group=groups.get(root.id)||{root,matched:false,children:[]};
    if(parent)group.children.push(work);
    else group.matched=true;
    groups.set(root.id,group);
  }
  return [...groups.values()].flatMap(({root,matched,children})=>{
    const currentChild=children.some(work=>work.id===s.archiveId);
    const expanded=filtered||(s.filter.expandedWorks?.[root.id]??currentChild);
    return [{work:root,matched,count:children.length,expanded,toggle:children.length>0&&!filtered},
      ...(expanded?children.map(work=>({work,matched:true,child:true})):[])];
  });
}
export function archive(s) {
  const groups=archiveGroups(s), rows=groups.filter(entry=>entry.matched).map(entry=>entry.work);
  const matchCount=archiveRows(s).length, current=s.works.find(w=>w.id===s.archiveId);
  const f=s.filter, order=archiveColumns(s), sort=archiveSort(s);
  const sorting=[["","Keine Sortierung"],...Object.entries(sortLabels).flatMap(([key,label])=>
    [[key+":asc",label+" aufsteigend"],[key+":desc",label+" absteigend"]])];
  const columns = f.columns || s.mode === "Experte";
  const selected = rows.filter(w=>s.chosen.includes(w.id));
  const top = heading("", "Notenarchiv", "Werke, Ausgaben und vorhandene Stimmen an einem Ort.",
    (current&&s.forms.archiveMatrixContext?.work===current.id?link("Zur Projektmatrix",s.forms.archiveMatrixContext.target,"left","btn"):"")+
    button("Filter", "archive-options","",{glyph:"settings",pressed: f.options || false}) +
    button("Werk anlegen","work-edit","",{kind:"primary",glyph:"plus"}));
  const tools = `<div class="toolbar">
    ${search("Archiv durchsuchen","query",f.query,"Titel, Komponist oder Stichwort …")}
    ${f.options ? catalogFilters(s.works,f,"",Boolean(f.allFilters)) : ""}
    ${f.options ? button("Alle Filter","archive-all-filters","",{glyph:"list",pressed:Boolean(f.allFilters)}) : ""}
    ${(f.query || archiveFacets.some(key=>f[key])) ? button("Filter zurücksetzen","filter-reset","",{kind:"ghost"}) : ""}
    ${button(s.showPdf ? "Vorschau ausblenden" : "Vorschau einblenden","toggle-preview","",{glyph:"panel",kind:"push"})}
    </div>`;
  return top + (current&&s.forms.archiveMatrixContext?.work===current.id?`<p class="info">${h(s.forms.archiveMatrixContext.label)}</p>`:"") + `<p class="simple-guide info">Suche zuerst ein Werk. Wähle anschließend im Detail die Stimme, deren Noten du sehen möchtest.</p>` + tools +
    `<div class="stage archive-stage ${s.showPdf ? "" : "stage-no-viewer"}" style="--archive-split:${Number(f.split)||46}%">
      <section class="list-panel" aria-label="Werkliste">
        <header class="panel-head flex results-header"><div><h2>Werke <span class="chip">${matchCount}</span></h2></div>
        ${select("Sortierung","sort",sorting,sort.key?sort.key+":"+sort.direction:"")}</header>
        <div class="table-wrap" data-scroll="archive-results">
        ${rows.length ? `<table class="data-table archive-table"><colgroup><col style="width:39px">${order.map(key=>`<col data-width-column="${key}" class="${key==="duration"?"optional-col "+(columns?"force":""):""}" style="width:${Number(f.columnWidths?.[key])||({title:160,genre:86,duration:60,availability:124}[key])}px">`).join("")}</colgroup><thead><tr><th><input type="checkbox" data-act="archive-all" aria-label="Alle sichtbaren Werke auswählen" ${selected.length===rows.length?"checked":""}></th>
        ${order.map(key=>sortHeader(s,key,columns)).join("")}</tr></thead><tbody>
        ${groups.map(({work:w,matched,count,expanded,toggle,child})=>`<tr class="${w.id===s.archiveId?"active":""} ${child?"archive-movement":""}">
          <td>${matched?`<input type="checkbox" ${attr("archive-check",w.id)} aria-label="${h(w.title)} auswählen" ${s.chosen.includes(w.id)?"checked":""}>`:""}</td>
          ${order.map(key=>`<td data-archive-cell="${key}" class="${key==="duration"?"optional-col "+(columns?"force":""):""}">${key==="title"?
            `<div class="archive-work-name">${toggle?`<button type="button" class="btn icon-only archive-movement-toggle" ${attr("archive-movements",w.id)} aria-expanded="${expanded}" title="${count} weitere Sätze" aria-label="Sätze zu ${h(w.title)} ${expanded?"einklappen":"aufklappen"}">${icon(expanded?"down":"right")}</button>`:""}<div>
            <button class="record" ${attr("archive-work",w.id)} aria-label="${h(w.title)}">${h(child?w.title.replace(/^.* · (?=Satz \d+$)/,""):w.title)}</button><small>${h(w.composer)}</small></div></div>`:
            key==="availability"?status(missingVoices(w).length?"Teilstimmen fehlen":"Vollständig"):h(w[key])}</td>`).join("")}
        </tr>`).join("")}</tbody></table>` : empty("Keine passenden Werke","Passe Suchbegriff oder Filter an.",button("Filter zurücksetzen","filter-reset"))}
        </div><footer class="panel-foot"><span>${matchCount} von ${s.works.length} Werken${rows.length<matchCount?" · "+rows.length+" sichtbar":""}${selected.length ? " · " + selected.length + " ausgewählt":""}</span>
        ${selected.length ? button("Zum Projekt hinzufügen","archive-add",selected.map(w=>w.id).join(","),{glyph:"plus"}) : `<span class="expert-callout"><kbd class="key">/</kbd> Suche</span>`}</footer>
      </section>
      <div class="archive-divider" role="separator" aria-label="Breite der Werkliste" aria-orientation="vertical"
        aria-valuemin="28" aria-valuemax="72" aria-valuenow="${Number(f.split)||46}" tabindex="0" data-archive-divider></div>
      ${current ? archiveDetail(s,current) : `<div class="detail-panel">${empty("Kein Werk gewählt","Wähle ein Werk aus der Liste.")}</div>`}
    </div>`;
}
function archiveDetail(s,w) {
  const voice=voices[s.archiveVoice] || voices[0];
  const notation=s.tabs["notation:"+w.id] || w.preferred?.[voice.id] || editions(voice.id)[0];
  const published=publishedPart(w,voice.id,notation);
  const key=published?.pdf||w.approved?.[voice.id]?.pdf || (w.pdf==="booklet" && voice.id >= 27 ? "bookletBass" : w.pdf);
  const fixture=fixtures[key], missing=!published&&w.missing.includes(voice.id), viewerId="arc-"+w.id;
  const collection=w.pdf==="booklet";
  const indexed=w.bookletEntries?.[(voice.id>=27?"bass":"upper")+":"+Number(s.forms.bookletNumber||87)];
  let detail;
  if (s.archiveTab==="Matrix") {
    detail=`<div class="panel-body">${workMatrix(s,w,true)}</div>`;
  } else if (s.archiveTab==="Partituren") {
    detail=archiveScores(s,w);
  } else if (s.archiveTab==="Werk & Metadaten") {
    detail=`<div class="panel-body stack"><h3>Werkdaten</h3><div class="setting-grid"><p>Komponist<br><strong>${h(w.composer)}</strong></p><p>Arrangeur<br><strong>${h(w.arranger || "–")}</strong></p><p>Gattung<br><strong>${h(w.genre)}</strong></p><p>Effektive Dauer<br><strong>${h(w.duration)}</strong></p><p>Stichwörter<br><strong>${h(w.tags)}</strong></p><p>${collection?"Enthaltene Werke":"Sätze / Werkbezug"}<br><strong>${collection?"125 selbstständige Stücke":"Einzelsatz im Demo-Katalog"}</strong></p></div>${button("Werk bearbeiten","work-edit",w.id,{glyph:"settings"})}</div>`;
  } else if(s.archiveTab==="Herkunft") {
    detail=`<div class="panel-body stack"><h3>Quelldokument und Revisionen</h3><p>RAW / Demo / ${h(w.title)}.pdf</p><p>Bestätigte Zuordnungsrevision: <strong>${w.version}</strong></p><p>Die Demodateien sind synthetisch. Der Manifest-Eintrag führt Format, Prüfsumme und Variantenherkunft.</p><a class="btn" href="/corpus-manifest.json" target="_blank" rel="noopener">Korpusmanifest öffnen</a>${Object.values(w.approved || {}).map(a=>`<p>Revision ${a.revision} · ${h(a.source)}</p>`).join("")}</div>`;
  } else if(s.archiveTab==="Verwendung") {
    detail=`<div class="panel-body stack"><h3>In Projekten</h3>${s.projects.filter(p=>p.positions.some(slot=>slot.work===w.id)).map(p=>link(p.title,"projekte/"+p.id,"projects","btn")).join("") || "<p>Dieses Werk ist noch in keinem Projekt enthalten.</p>"}</div>`;
  } else {
    detail=`<div class="panel-head flex archive-edition"><div class="inline">${voiceSelect("archiveVoice",voice.id)}${notationSelect("archiveNotation",voice.id,notation)}</div>${tool("Diese Ausgabe bevorzugen","check","prefer-edition",w.id,missing)}</div>
      ${collection ? `<div class="panel-head flex"><div><strong>Originalheft · 125 Stücke</strong><p>${indexed?h(indexed.title)+" · S. "+indexed.first+(indexed.last>indexed.first?"–"+indexed.last:""):"Fundstellen je Stimme"}</p></div><div class="inline">${input("Stück","bookletNumber",s.forms.bookletNumber || "87",{type:"number",min:1,max:125})}${button("Aufrufen","booklet-go",w.id,{glyph:"right"})}${tool("Fundstelle erfassen","plus","booklet-index",w.id)}</div></div>` : ""}
      ${missing ? empty("Stimme fehlt","Bestätige eine passende Quelle im Eingang, bevor diese Stimme verwendet wird.",link("Zum Eingang","eingang","inbox","btn")) :
      s.showPdf ? viewer(key,viewerId,s,{label:"Bestätigte Demo-Ausgabe",fit:"reading",total:fixture.pages,expanded:s.expanded===viewerId,
        footer:`${h(fixture.label)} · ${h(notation)}${w.preferred?.[voice.id]===notation?" · Bevorzugte Ausgabe":""}`}) :
      `<div class="panel-body"><p>${h(fixture.label)} · Bestätigte Demo-Ausgabe</p></div>`}
      <footer class="panel-foot"><span>${collection ? "Original vollständig erhalten" : "Lesefassung"}</span><div class="actions">
      ${missing ? "" : button("PDF herunterladen","download-fixture",key,{glyph:"export"})}
      ${button("Zum Projekt", "archive-add",w.id,{glyph:"plus"})}</div></footer>`;
  }
  return `<section class="detail-panel" aria-label="Werkdetails"><header class="panel-head">
    <div class="section-head"><h2>${h(w.title)}</h2>${link("Werk bearbeiten","archiv/"+w.id+"/bearbeiten","settings","btn")}</div>
    <p>${h(w.composer)}${w.arranger?" · Arr. "+h(w.arranger):""} · ${h(w.genre)}</p>
    <div class="detail-meta">${status(missingVoices(w).length ? "Teilstimmen fehlen" : "Vollständig")}${collection ? '<span class="chip">Sammlung</span>' : '<span class="chip">Blasorchester</span>'}<span class="chip">${h(w.duration)} min</span></div></header>
    ${tabs(archiveTabs,s.archiveTab,"archive-tab")}${detail}</section>`;
}
const errors = ["Fehler","Quelle fehlt","Unterbrochen"];
function workMatrix(s,w,interactive=false){
  const missing=missingVoices(w);
  const stock=v=>missing.includes(v.id)?"Fehlt":"Bereit";
  const rows=[...voices].sort((a,b)=>Number(missing.includes(b.id))-Number(missing.includes(a.id)));
  return `<div class="stack"><h2>Stimmenbestand</h2>
    <p>${missing.length?"Fehlende Teilstimmen: "+missing.map(i=>voices[i]?.name).filter(Boolean).join(", "):"Alle vorgesehenen Teilstimmen sind im Demo-Bestand vorhanden."}</p>
    ${tableGrid(s,"work-voices",[
      {id:"part",label:"Teilstimme",value:v=>v.name,cell:v=>interactive?button(v.name,"matrix-voice",String(v.id)):h(v.name)},
      {id:"notation",label:"Notensatz",value:v=>v.variant,facet:true,width:148},
      {id:"stock",label:"Bestand",value:stock,cell:v=>status(stock(v)),facet:true,width:96},
    ],rows,{label:"Stimmenbestand"})}</div>`;
}
export function workWorkspace(s,w){
  if(!w)return empty("Werk fehlt","Wähle ein Werk aus dem Archiv.",link("Zum Archiv","archiv","left","btn"));
  return heading("Notenarchiv / Werk bearbeiten",w.title,[w.composer,w.arranger,w.genre,w.duration].filter(Boolean).join(" · "),
    (s.forms.printReturn?.work===w.id?button("Zur Druckvorschau","print-return","",{glyph:"left"}):link("Zurück zum Werk","archiv/"+w.id,"left","btn"))+button("Werkdaten bearbeiten","work-edit",w.id,{glyph:"settings"}))+
    `<div ${splitAttrs(s,"work")}><section class="surface">${workMatrix(s,w)}</section>
      ${splitDivider(s,"work")}
      <section class="surface stack"><h2>Werkeinstellungen</h2>
        <label class="inline"><input type="checkbox" ${attr("work-score-toggle",w.id)} ${w.noScore?"checked":""}> Keine Partitur vorgesehen</label>
        <p>Diese Entscheidung gilt für das Werk. Bei Dirigiermappen wird die Position als „Nicht vorgesehen“ angezeigt.</p>
        <h3>Verwendung in Projekten</h3>${s.projects.filter(p=>p.positions.some(slot=>slot.work===w.id)).map(p=>link(p.title,"projekte/"+p.id,"projects","btn")).join("")||"<p>Noch keinem Projekt zugeordnet.</p>"}
      </section></div>`;
}
function membersGrid(s){
  const voice=m=>voices[m.voice]?.name||"", active=m=>m.active?"Aktiv":"Inaktiv";
  return tableGrid(s,"members",[
    {id:"name",label:"Mitglied",value:m=>m.name,width:155,cell:m=>`<button class="record" ${attr("member-edit",m.id)}>${h(m.name)}</button><small>${active(m)}</small>`},
    {id:"group",label:"Orchestergruppe",value:m=>m.ensemble||"",facet:true,width:138},
    {id:"voice",label:"Reguläre Stimme",value:voice,facet:true,width:133,cell:m=>h(voice(m))+`<small>${h(m.notation)}</small>`},
    {id:"alternative",label:"Alternative Stimme",value:m=>voices[m.alternateVoice]?.name||"–",width:125},
    {id:"status",label:"Status",value:active,facet:true,width:82,cell:m=>status(active(m))},
  ],s.members,{label:"Mitglieder und Stimmen",maxHeight:"64vh"});
}
export function masterData(s){
  return heading("Musikalische Organisation","Stammdaten","Mitglieder, Instrumentenzuordnungen und Orchestergruppen.",
    button("Mitglied anlegen","member-edit","",{glyph:"plus",kind:"primary"}))+
    `<div ${splitAttrs(s,"master")}><section class="surface stack"><h2>Mitglieder und Stimmen</h2>
      ${membersGrid(s)}</section>${splitDivider(s,"master","Breite der Mitgliederliste")}
      <section class="surface stack"><h2>Orchestergruppen</h2>${orchestraNames(s).map(group=>`<p><strong>${h(group)}</strong> · ${s.members.filter(m=>m.ensemble===group&&m.active).length} aktive Mitglieder</p>`).join("")}
      ${button("Gruppe anlegen","orchestra-edit","",{glyph:"plus"})}</section></div>`;
}
export function filteredQueue(s) {
  return s.queue.filter(q=>s.reviewFilter === "Alle" ||
    (s.reviewFilter === "Offen" && !["Freigegeben","Dublette ignoriert"].includes(q.status)) ||
    (s.reviewFilter === "Unklar" && ["Konflikt","Unklar","Dublette"].includes(q.status)) ||
    (s.reviewFilter === "Probleme" && errors.includes(q.status)) || q.status === s.reviewFilter);
}
export function review(s, generated) {
  const list=filteredQueue(s);
  const q=list.find(v=>v.id===s.reviewId) ?? list[0];
  const guide = s.reviewReturn ? `<p class="info" style="margin-bottom:9px">${s.forms.reviewMatrixContext?.queue===q?.id?h(s.forms.reviewMatrixContext.label):"Projektquelle prüfen"}. Nach der Freigabe kannst du zur bisherigen Projektansicht zurückkehren.</p>` :
    '<p class="simple-guide info">Notenblatt ansehen, Vorschlag prüfen und bei Bedarf berichtigen. Danach die Sichtprüfung festhalten und die Zuordnung bestätigen.</p>';
  const projectReturn=s.reviewReturn ? link(s.reviewReturn.endsWith("/partituren")?"Zu den Projektpartituren":"Zur Projektmatrix",s.reviewReturn,"left","btn") : "";
  const top = heading("Bearbeitung", "Eingang und Prüfung", "Quellen sichten, musikalisch zuordnen und für das Demo-Archiv freigeben.",
    (s.forms.printReturn?.queue===q?.id?button("Zur Druckvorschau","print-return","",{glyph:"left"}):projectReturn) + button("Importverlauf","sessions","",{glyph:"list"}) + button("RAW-Quellen indizieren","import","",{kind:"primary",glyph:"inbox"}));
  const filter=`<div class="actions" role="group" aria-label="Ansicht"><strong>Ansicht</strong>
    ${[["Offen","Offene Warteschlange"],["Alle","Alle Dokumente"],["Unklar","Unklare Zuordnung"],["Probleme","Probleme"],["Freigegeben","Freigegeben"]].map(([key,label])=>
      button(label,"review-filter",key,{pressed:s.reviewFilter===key})).join("")}</div>`;
  const batch=s.checked.filter(key=>s.queue.some(v=>v.id===key&&v.inspected&&v.status!=="Freigegeben"&&inspection(s,v).complete)).length;
  return top + guide + `<div class="toolbar">${filter}${s.mode==="Experte"?'<span class="chip">Alt + ← / → · Dokument wechseln</span>':""}${batch ? button(batch+" geprüfte Dokumente bestätigen","batch-confirm","",{kind:"primary",glyph:"check"}) : ""}</div>
  <div class="stage review-stage">
    <aside class="review-queue" aria-label="Prüfliste"><header class="panel-head"><h2>Prüfliste <span class="chip">${list.length}</span></h2><p>Sichtprüfung je Version</p></header>
    <div class="queue-lines" data-scroll="queue">${list.map(item=>`<button class="queue-item ${item.id===q?.id?"active":""}" ${attr("review-open",item.id)}><strong>${h(item.name)}</strong>${status(item.inspected && item.status!=="Freigegeben"?"Geprüft":reviewStatus(item),item.status==="Unklar"?"warn":undefined)}</button>`).join("") || empty("Prüfliste leer","Wähle eine andere Ansicht oder starte eine Indizierung.")}</div>
    <footer class="panel-foot"><span>${openCount(s)} offen</span>${link("Bearbeitungsstatus","einstellungen/Technische%20Diagnose","bolt","btn ghost")}</footer></aside>
    ${q ? reviewDetail(s,q,list,generated) : `<div class="review-center">${empty("Kein Dokument ausgewählt","Sobald ein Dokument vorliegt, siehst du hier das Notenblatt.")}</div>`}
    </div>`;
}
export const regionNameKey=value=>normalized(String(value||"").trim().replace(/\s+/g," "));
export function uniqueRegionName(regions,base){
  const names=new Set(regions.map(r=>regionNameKey(r.label)));
  if(!names.has(regionNameKey(base)))return base;
  let number=2;
  while(names.has(regionNameKey(base+" "+number)))number++;
  return base+" "+number;
}
export function regionsFor(s,q) {
  const saved=s.drafts[q.id]?.regions;
  if(saved){
    const result=[];
    for(const region of saved){
      const label=uniqueRegionName(result,region.label?.trim()||"Region");
      result.push(label===region.label?region:{...region,label});
    }
    return result;
  }
  return (q.pdf==="scoreMixed" ? mixedRegions(q) : q.pdf==="combined" ? [
    {id:"left",page:1,x:4,y:3,w:44,h:90,label:"Linke Hälfte",voice:0,work:"w7"},
    {id:"right",page:1,x:52,y:3,w:44,h:90,label:"Rechte Hälfte",voice:30,work:"w13"},
  ] : []);
}
function regionOverlay(q,regions,draft,selected,page) {
  const menu=draft.regionMenu;
  return `<div class="region-overlay ${draft.drawing?"draw":""}" data-region-frame="${h(q.id)}">
    ${regions.filter(r=>r.page===page).map(r=>{
      const key=q.id+":"+r.id, active=selected===r.id, editable=q.status!=="Freigegeben";
      const corners=regionPoints(r);
      const advanced=active&&draft.geometryRegion===r.id&&editable;
      const title=`<span class="region-label">${h(r.label||"Unbenannte Region")}${r.rotation?` <small title="Drehung in der Notenfolge">${r.rotation}°</small>`:""}</span>`;
      return r.points||advanced?`<svg class="region-shape" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <polygon points="${corners.map(p=>p.join(",")).join(" ")}" data-region-box="${h(key)}" ${attr("region-select",key)} data-selected="${active}" class="${r.purpose==="evidence"?"cue":""}"/></svg>
        <button class="region-shape-label" style="left:${corners[0][0]}%;top:${corners[0][1]}%" ${attr("region-select",key)} data-region-box="${h(key)}" aria-pressed="${active}">${title}</button>
        ${advanced?corners.map(([x,y],i)=>`<button type="button" class="geometry-corner" style="left:${x}%;top:${y}%"
          data-region-point="${h(key+":"+i)}" aria-label="Eckpunkt ${i+1} · Pfeiltasten zum Verschieben"></button>`).join(""):""}`:
        `<div class="region ${r.purpose==="evidence"?"cue":""}" style="left:${r.x}%;top:${r.y}%;width:${r.w}%;height:${r.h}%"
          data-region-box="${h(key)}" data-selected="${active}">
          <button type="button" class="region-select" ${attr("region-select",key)} aria-pressed="${active}" aria-label="${h(r.label)} auswählen" ${editable?'aria-haspopup="true"':""}>${title}</button>
          ${active&&editable?'<span class="region-corner" title="Größe ziehen"></span>':""}</div>`;
    }).join("")}
    ${menu&&regions.some(r=>r.id===menu.id&&r.page===page)?`<div class="region-context" role="group" aria-label="Erweiterte Geometrie"
      style="left:${Math.min(51,menu.x)}%;top:${Math.min(57,menu.y)}%">
      <strong>Erweiterte Geometrie</strong>
      ${button("90° links drehen","region-rotate",q.id+":"+menu.id+":-90")}
      ${button("90° rechts drehen","region-rotate",q.id+":"+menu.id+":90")}
      ${button(draft.geometryRegion===menu.id?"Eckpunkte ausblenden":"Eckpunkte ziehen","region-geometry",q.id+":"+menu.id)}
      ${button("Geometrie zurücksetzen","region-reset-geometry",q.id+":"+menu.id)}
    </div>`:""}
  </div>`;
}
function reviewDetail(s,q,list,generated) {
  const ix=list.findIndex(a=>a.id===q.id), f=fixtures[q.pdf], tab=s.tabs["review:"+q.id] || "Zuordnung";
  const draft=s.drafts[q.id] || {}, regions=regionsFor(s,q);
  const page=s.pages["review-"+q.id]?.page || 1;
  const sequence=notationRegions(regions), applied=draft.appliedScans;
  const hasPrepared=Boolean(Object.keys(applied||{}).length);
  const reviewPdf=hasPrepared&&(tab==="Regionen"||tab==="Zuordnung")?"prepared-"+q.id:q.pdf;
  if(reviewPdf!==q.pdf&&f&&!f.broken){
    generated[reviewPdf]={bytes:encode(Array.from({length:f.pages},(_,i)=>preparedPage(q.pdf,i+1,applied)))};
  }
  const showingPreview=!!draft.segmentPreview&&sequence.length>0;
  const logicalIndex=Math.min(s.pages["seg-"+q.id]?.page||1,sequence.length)-1;
  const region=showingPreview?sequence[logicalIndex]:regions.find(r=>r.id===draft.selected&&r.page===page)||regions.find(r=>r.page===page);
  const selected=region?.id;
  const proposal=selected&&draft.regionProposal?.textLayer&&draft.regionProposal.region===selected?draft.regionProposal:null;
  const evidence=draft.evidence && page===1 ? '<div class="region-overlay"><div class="region" style="left:7%;top:3%;width:86%;height:13%;pointer-events:none">Kopfzeile</div></div>' : "";
  const overlay=tab==="Regionen" ? regionOverlay(q,regions,draft,selected,page) : evidence;
  const duplicateOf=q.status==="Dublette"?s.queue.find(item=>item!==q&&item.pdf===q.pdf&&item.status!=="Dublette ignoriert"):null;
  const inspectable=q.pdf && !f?.broken && !errors.includes(q.status) && !["Freigegeben","Dublette ignoriert"].includes(q.status);
  const ready=inspectable && !f?.scoreMixed && !f?.combined && Boolean(q.work) && q.role!=="Unklar" && (q.role==="Partitur"?Boolean(q.scoreType):q.voice!=="");
  let panel, center, footer="";
  if (tab==="Regionen" && f && !f.broken) {
    const key=region?q.id+":"+region.id:"";
    const isEvidence=region?.purpose==="evidence";
    const issues=region&&!isEvidence?regionBlockers(region,regions,q):[];
    const chosen=region ? `<div class="stack region-inspector">
      <strong>Originalseite ${region.page}${showingPreview?" · Vorschauseite "+(logicalIndex+1):""}</strong>
      ${input("Regionsname","regionName:"+key,region.label)}
      ${select("Verwendung","regionPurpose:"+key,[["notation","Notenausschnitt"],["evidence","Nur Erkennungsbeleg"]],isEvidence?"evidence":"notation",inspectable?"":"disabled")}
      ${!showingPreview?button("Bereich erkennen","region-recognize",key,{glyph:"search",disabled:!inspectable}):""}
      ${proposal?`<div class="info stack"><p>${proposal.prepared?"Textschicht der aufbereiteten Seite":"Textschicht der Originalseite (Demo)"}: ${h([proposal.title,voices[proposal.voice]?.name].filter(Boolean).join(" · ")||"Kein eindeutiger Beleg in dieser Markierung")}. Prüfe die Beschriftung.</p>
        ${proposal.ambiguous?"<p>Mehrere Werke passen zum Titel. Wähle das Werk manuell.</p>":""}
        ${!isEvidence&&(proposal.work||proposal.voice!=null)?button("Vorschlag übernehmen","region-accept",key):""}
        ${proposal.newTitle?button("Neues Werk zur Bibliothek hinzufügen…","region-new-work",key):""}</div>`:""}
      ${!isEvidence?`${select("Werk der Region","regionWork:"+key,workOptions(s),region.work??q.work)}
      ${regionRole(q,region)}
      ${region.role!=="Partitur"?voiceSelect("regionVoice:"+key,region.voice,"Musikalische Stimme"):""}
      ${region.role!=="Partitur"&&editions(region.voice).length&&(editions(region.voice).length>1||region.notation==="")?select("Notation der Region","regionNotation:"+key,
        [["","Notation auswählen"],...editions(region.voice).map(n=>[n,n])],region.notation??editions(region.voice)[0]):""}
      ${issues.map(issue=>`<p class="warning-box">${h(issue)}</p>`).join("")}`:"<p>Dieser Bereich liefert Hinweise und bleibt außerhalb der Seitenfolge.</p>"}
      ${!showingPreview&&!region.points?`<details class="region-coordinates"><summary>Position und Größe</summary>
      <div class="setting-grid">${[["x","Links"],["y","Oben"],["w","Breite"],["h","Höhe"]].map(([key,l])=>input(l+" (%)","region:"+q.id+":"+region.id+":"+key,region[key],{type:"number",min:0,max:100})).join("")}</div></details>`:""}
      <div class="actions">${!isEvidence?button("Nach oben","region-order",key+":-1")+button("Nach unten","region-order",key+":1"):""}${button("Entfernen","region-remove",key,{kind:"danger"})}</div></div>` : "<p>Ziehe eine Markierung auf der angezeigten Seite.</p>";
    const card=(r,i)=>`<button type="button" class="region-card" ${attr("region-select",q.id+":"+r.id)} aria-pressed="${selected===r.id}">
      <span class="region-card-image"><canvas data-region-thumb="${h(reviewPdf)}" data-source-page="${r.page}" data-bounds="${[r.x,r.y,r.w,r.h].join(",")}" aria-hidden="true"></canvas></span>
      <span><strong>${h(r.label||"Unbenannte Region")}</strong><small>${i===null?"Erkennungsbeleg":"Ausschnitt "+(i+1)} · S. ${r.page}${r.checked&&i!==null?" · Geprüft":""}</small></span></button>`;
    const currentRevision=draft.regionRevisions?.at(-1);
    const sourceInspection=inspection(s,q);
    const covered=new Set((currentRevision?.assets||[]).filter(asset=>asset.published).flatMap(asset=>asset.regions.map(r=>r.page)).concat(sourceInspection.pages));
    const remaining=Array.from({length:f.pages},(_,i)=>i+1).filter(number=>!covered.has(number));
    const compound=f.scoreMixed||f.combined;
    const files=(draft.regionRevisions||[]).slice().reverse().map((revision,i)=>{
      const downloads=revision.assets.map(asset=>{
        const key=q.id+":"+revision.id+":"+asset.id;
        const publishable=i===0&&draft.segmentApproved&&asset.work&&!asset.published;
        return `<div class="stack"><div class="inline">${status(asset.published?"Im Demo-Archiv freigegeben":publishable?"Geprüft · zur Demo-Freigabe bereit":asset.work?"Gespeicherter Stand":"Älterer Stand · zum Freigeben erneut speichern",asset.published?"good":"neutral")}</div>
          <div class="actions">${button(asset.title+" · "+asset.material+" · "+asset.regions.length+" S.","region-download",key,{glyph:"export"})}
          ${publishable?button("Im Demo-Archiv freigeben","region-publish",key,{glyph:"check"}):""}
          ${asset.published?link("Im Archiv ansehen","archiv/"+asset.work+"?result="+asset.published.pdf,"archive","btn"):""}</div></div>`;
      }).join("");
      return `<details class="region-help" ${i===0?"open":""}><summary>Demo-Revision ${draft.regionRevisions.length-i} · ${revision.assets.length} PDF-Datei(en)</summary><div class="stack">${downloads}</div></details>`;
    }).join("");
    panel=`<h3>Notenausschnitte und Belege</h3>
      <p class="info">${hasPrepared?"Regionen verwenden die gespeicherte Aufbereitung der jeweiligen Seite. Prüfe die Lage vorhandener Markierungen nach jeder Bearbeitung.":"Regionen verwenden die Originalseiten. Gespeicherte Scanaufbereitung wird seitenweise übernommen."}</p><details class="region-help"><summary>Wann sind mehrere Markierungen sinnvoll?</summary>
      <p>Auf einem Sammelscan bilden getrennte Ausschnitte einzelne Stimmen oder Abschnitte. Belege wie Titel und Instrumentenname dürfen sich mit Notenausschnitten überschneiden. Zwei Notenausschnitte derselben Seite dürfen sich nicht überschneiden, damit Musik nicht doppelt in der Folge landet.</p></details>
      <div class="actions">${button(draft.drawing?"Zeichnen beenden":"Region zeichnen","region-draw",q.id,{pressed:!!draft.drawing,disabled:!inspectable})}
      ${button("Ganze Seite","region-full",q.id,{glyph:"plus",disabled:!inspectable})}</div>
      <div class="region-cards" aria-label="Notenfolge">${sequence.map(card).join("")}</div>
      ${!showingPreview&&regions.some(r=>r.purpose==="evidence")?`<div class="region-cards" aria-label="Erkennungsbelege">${regions.filter(r=>r.purpose==="evidence").map(r=>card(r,null)).join("")}</div>`:""}
      ${chosen}<div class="actions">${button("Rückgängig","region-undo",q.id,{glyph:"undo",disabled:!draft.undo?.length})}
      ${button(showingPreview?"Dokument ansehen":"Folge vorschauen","region-preview",q.id,{glyph:"book",disabled:!sequence.length})}</div>
      ${draft.segmentApproved&&files?status("Demo-Revision gespeichert","good"):""}
       ${files?`<h3>Gespeicherte Demo-PDFs</h3><p>Download und Freigabe sind getrennte Schritte. Freigegebene Ergebnisse sind im lokalen Demo-Archiv und für neue Demo-Ausgaben verfügbar.</p>${files}`:""}
      ${compound&&inspectable?`<h3>Sammelscan abschließen</h3>
        <p>${remaining.length?"Auf weitere Ausschnitte prüfen · Seite "+remaining.join(", "):"Alle Quellseiten sind berücksichtigt."}</p>
        ${!showingPreview&&(!covered.has(page)||sourceInspection.pages.includes(page))?button(sourceInspection.pages.includes(page)?"Vermerk für Seite "+page+" aufheben":"Seite "+page+" geprüft · keine weiteren Ausschnitte","inspect-page",q.id,{pressed:sourceInspection.pages.includes(page)}):""}
        ${button("Sammelscan abschließen (Demo)","region-finish",q.id,{disabled:!!remaining.length||!draft.segmentApproved||!currentRevision?.assets.every(asset=>asset.published)})}`:""}`;
    if(showingPreview){
      footer=`<small>Bestätige jeden vollständigen Notenausschnitt. Danach wird die Folge speicherbar.</small>
        ${region?button(region.checked?"Bestätigung aufheben":"Ausschnitt bestätigen","region-check",q.id+":"+region.id,
          {glyph:"check",pressed:!!region.checked,disabled:!!issues.length||!inspectable}):""}
        ${button("Getrennte PDFs speichern","region-save",q.id,{kind:"primary",glyph:"check",
          disabled:!inspectable||Boolean(draft.segmentApproved&&currentRevision?.assets.every(asset=>asset.work))||sequence.some(r=>!r.checked||regionBlockers(r,regions,q).length)})}`;
      const key="segments-"+q.id, pages=sequence.map(r=>regionPage(preparedPage(q.pdf,r.page,applied),r));
      generated[key]={bytes:encode(pages)};
      const segId="seg-"+q.id;
      center=viewer(key,segId,s,{label:"Entwurf · logische Seiten",total:pages.length,expanded:s.expanded===segId});
    }
  } else if (tab==="Scanaufbereitung" && f && !f.broken) {
    const edit=draft.scanPages?.[page]||draft, values=scanValues(edit);
    const processed="enh-"+q.id;
    generated[processed]={bytes:encode([scanPreview(source(q.pdf,page),values)])};
    const names=["oben links","oben rechts","unten rechts","unten links"], edges=["oben","rechts","unten","links"];
    const boundary=`<div class="scan-boundary" data-scan-boundary="${h(q.id)}">
      <svg class="scan-edge" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polygon points="${values.corners.map(p=>p.join(",")).join(" ")}"/></svg>
      ${values.corners.map(([x,y],i)=>`<button class="scan-corner" type="button" data-scan-corner="${i}" style="left:${x}%;top:${y}%" aria-label="Papierecke ${names[i]} verschieben"></button>`).join("")}
      ${values.corners.map(([x,y],i)=>{const [nx,ny]=values.corners[(i+1)%4];return `<button class="scan-edge-handle" type="button" data-scan-edge="${i}" style="left:${(x+nx)/2}%;top:${(y+ny)/2}%" aria-label="Papierkante ${edges[i]} parallel verschieben"></button>`;}).join("")}</div>`;
    const ranges=fields=>fields.map(([key,label])=>{
      const [min,max,step]=scanRanges[key], field=key+":"+q.id;
      return `<div class="range scan-range"><label><span>${label}</span><input type="range" min="${min}" max="${max}" step="${step}" value="${values[key]}" data-key="${field}"></label>
        <label class="scan-exact"><input type="number" aria-label="${label} genau eingeben" min="${min}" max="${max}" step="any" value="${values[key]}" data-key="scanExact:${field}"></label></div>`;
    }).join("");
    const mode=draft.scanMode||"compare", expandId="scan-"+q.id, expanded=s.expanded===expandId;
    const before=viewer(q.pdf,"review-"+q.id,s,{label:"Vorher · Originalseite "+page,total:f.pages,overlay:edit.showEdges!==false?boundary:"",canRotate:false,expandId});
    const after=viewer(processed,processed,s,{label:"Nachher · Entwurf",total:1,expandId});
    center=`<div class="scan-workbench ${expanded?"viewer-expanded":""}">
      <div class="toolbar scan-toolbar" role="group" aria-label="Scanvorschau">
        ${[["before","Vorher"],["after","Nachher"],["compare","Nebeneinander"]].map(([key,label])=>button(label,"scan-mode",q.id+":"+key,{pressed:mode===key})).join("")}
        ${mode==="after"?`${tool("Vorherige Originalseite","left","scan-page",q.id+":-1",page<=1)}<span>${page} / ${f.pages}</span>${tool("Nächste Originalseite","right","scan-page",q.id+":1",page>=f.pages)}`:""}
        ${expanded?button("Vorschau verkleinern","pdf-expand",expandId):""}
      </div><div class="preview-pair ${mode==="compare"?"":"single"}">${mode!=="after"?before:""}${mode!=="before"?after:""}</div></div>`;
    panel=`<h3>Scan bearbeiten · Seite ${page}</h3>
      <div class="actions">${button("Automatisch","scan-auto",q.id,{glyph:"bolt"})}
      ${button("Papierrahmen","scan-edges",q.id,{pressed:edit.showEdges!==false})}</div>
      ${edit.autoMessage&&!edit.autoPending?`<p class="info">${h(edit.autoMessage)}</p>`:""}
      ${edit.autoPending?`<div class="warning-box stack"><p>${h(edit.autoMessage)}</p>
      <div class="actions">${button("Vorschlag bestätigen","scan-auto-confirm",q.id,{glyph:"check"})}${button("Verwerfen","scan-auto-discard",q.id)}</div></div>`:""}
      ${select("Profil","profile:"+q.id,[["","Manuell"],["soft","Schonend"],["scan","Leicht schiefer Scan"],...(s.scanProfiles||[]).map(p=>[p.id,p.name])],edit.profile||"")}
      ${edit.profileModified?'<small>Profilwerte für diese Seite angepasst.</small>':""}
      ${button("Profil speichern","scan-profile",q.id,{glyph:"settings",disabled:!!edit.autoPending})}
      <h3>Ausrichtung und Tonwerte</h3>
      ${select("Farbmodus","toneMode:"+q.id,[["color","Farbe"],["gray","Graustufen"],["mono","Schwarzweiß"],["photo","Foto · unveränderte Tonwerte"]],values.toneMode)}
      ${values.toneMode!=="photo"?`<div class="actions" role="group" aria-label="Tonwert-Voreinstellungen (Demo)">${[["light","Papier aufhellen"],["balanced","Ausgewogen"],["detail","Feine Zeichen"]].map(([key,label])=>button(label,"scan-tones",q.id+":"+key,{pressed:Object.entries(tonePresets[key]).every(([k,v])=>values[k]===v)})).join("")}</div>`:""}
      ${values.toneMode==="mono"?`${ranges([["threshold","Schwelle (%)"]])}<small>Hellere Flächen werden weiß. Senke die Schwelle, wenn der Papierhintergrund noch dunkel ist.</small>`:""}
      ${ranges([["deskew","Rotation (°)"],["scale","Skalierung (%)"],["shiftX","X-Verschiebung (%)"],["shiftY","Y-Verschiebung (%)"],["border","Beschnitt (%)"]])}
      ${values.toneMode!=="photo"?ranges([["contrast","Kontrast (%)"],["black","Schwarzwert (%)"]]):""}
      <h3>Papierrahmen</h3><p>Ziehe Ecken einzeln oder verschiebe eine Kante parallel. Kontrolliere die Ränder in „Nachher“, bevor du speicherst.</p>
      ${button("Papierrahmen zurücksetzen","scan-reset-frame",q.id)}
      `;
    footer=`<small>Noten am Rand visuell prüfen. Beim Speichern wird die aufbereitete Seite zur Grundlage für die Regionen.</small>
      ${button("Seite speichern und für Regionen übernehmen","derivative-create",q.id,{kind:"primary",disabled:!!edit.autoPending})}
      ${edit.derivative?button("Bearbeitung visuell freigeben","derivative-approve",edit.derivative,{disabled:!!s.derivatives.find(d=>d.id===edit.derivative)?.approved}):""}`;
  } else {
    panel=`<h3>Erkennungsbelege <span class="chip">Simuliert</span></h3>
      <div class="${["Konflikt","Unklar","Dublette",...errors].includes(q.status)?"warning-box":"doc-meta"}">${h(q.evidence)}</div>
      ${f && !f.broken ? button(draft.evidence?"Beleg ausblenden":"Kopfzeile zeigen","review-evidence",q.id,{glyph:"search"}) : ""}
      ${inspectable?button("Automatisch","review-auto",q.id,{glyph:"bolt"}):""}
      ${draft.reviewProposal?(`<div class="info stack">
        <p>Demo-Textschicht: ${h(draft.reviewProposal.title||"Kein eindeutiger Werktitel")}${draft.reviewProposal.partLabel?" · "+h(draft.reviewProposal.partLabel):""}</p>
        <small>${draft.reviewProposal.mixed?"Trenne Partitur und Einzelstimme im Reiter Regionen.":draft.reviewProposal.partLabel&&draft.reviewProposal.voice==null?"Stimmnummer auf dem Notenblatt prüfen und auswählen.":"Übernommene Werte vor der Freigabe prüfen."}</small>
        ${draft.reviewProposal.title&&!s.works.some(w=>normalized(w.title)===normalized(draft.reviewProposal.title))?button("Neues Werk anlegen …","review-new-work",q.id):""}</div>`):""}
      ${duplicateOf?`<div class="info stack"><p>Alle Seiten sind bereits in der identischen Originaldatei enthalten. Vorschlag: Originaldatei behalten und diese Kopie aus der offenen Liste nehmen.</p>
        ${link(duplicateOf.name+" ansehen","eingang/"+duplicateOf.id+"?filter=Alle","left","btn")}${button("Zweitdatei ignorieren","review-skip-duplicate",q.id)}</div>`:""}
      ${q.status==="Dublette ignoriert"?button("Zweitdatei erneut prüfen","review-restore-duplicate",q.id):""}
      <div class="section-divider stack"><h3>Musikalische Zuordnung · ganze Datei</h3><small>Gerade sichtbar: Originalseite ${page}. Für einzelne Stimmen auf einem Sammelscan den Reiter „Regionen“ nutzen.</small>
      ${hasPrepared?'<p class="info">Die Vorschau verwendet die gespeicherte Scanaufbereitung.</p>':""}
      ${f?.scoreMixed?button("Partitur und Stimme trennen","review-tab:"+q.id,"Regionen",{glyph:"layers"}):""}
      ${select("Werk","reviewWork:"+q.id,workOptions(s),q.work,!inspectable?"disabled":"")}
      ${reviewRole(q)}
      ${q.role==="Partitur"?"":!inspectable ? `<p>${h(voices[q.voice]?.name)} · ${h(editions(q.voice)[0])}</p>` : voiceSelect("reviewVoice:"+q.id,q.voice)}
      <p>Quelle: RAW / Demo / ${h(q.name)} · Prüfstand ${(q.reviewRevision||0)+1}</p>
      ${s.mode==="Experte"?`<p>Belegart: ${q.pdf==="faint"?"OCR-Demobeleg":"PDF-Text / Demobeleg"} · Regelstand Demo-01</p>`:""}
      </div>`;
    if(inspectable&&!f?.scoreMixed&&!f?.combined){
      const check=inspection(s,q), marked=check.pages.includes(page);
      footer=`<small>${check.pages.length} von ${check.total} Seiten als gesichtet markiert · Seite ${page}</small>
      ${button(marked?"Sichtmarkierung für diese Seite aufheben":"Diese Seite als gesichtet markieren","inspect-page",q.id,{glyph:"check",pressed:marked})}
      ${button(q.inspected&&check.complete?"Sichtprüfung festgehalten":"Sichtprüfung festhalten","inspect",q.id,{glyph:"check",disabled:!ready||!check.complete||q.inspected})}
      ${button("Zuordnung bestätigen (Demo)","confirm-one",q.id,{kind:"primary",disabled:!q.inspected||!ready||!check.complete})}
      <div class="actions">${q.inspected?`<label class="inline"><input type="checkbox" ${attr("review-check",q.id)} ${s.checked.includes(q.id)?"checked":""}> Für Stapel</label>`:""}${button("Zurückstellen","defer",q.id,{kind:"ghost",disabled:q.status==="Zurückgestellt"})}</div>`;
    }
    else if(errors.includes(q.status)) footer=button(q.status==="Unterbrochen"?"Verarbeitung wiederaufnehmen (Demo)":"Intakte Demo-Quelle bereitstellen","recover",q.id,{kind:"primary",glyph:"undo"});
  }
  const viewerId="review-"+q.id;
  center ||= viewer(reviewPdf,viewerId,s,{label:hasPrepared?"Dokument · mit Scanaufbereitung":f?.label || "Originalquelle",total:f?.pages,canRotate:tab!=="Regionen",overlay,expanded:s.expanded===viewerId,footer:hasPrepared?"Gespeicherte Aufbereitung je Seite":"Originalquelle · unverändert"});
  return `<section class="review-center"><div class="panel-head flex"><div><h2>${h(q.name)}</h2><div class="detail-meta">${status(reviewStatus(q),q.status==="Unklar"?"warn":undefined)}</div></div>
    <div class="actions">${tool("Vorheriges Dokument","left","queue-step","-1",ix<=0)}${tool("Nächstes Dokument","right","queue-step","1",ix>=list.length-1)}</div></div>${center}</section>
  <section class="review-tools" aria-label="Prüfwerkzeuge"><nav class="tabs review-steps" aria-label="Prüfablauf">${reviewTabs.map((name,i)=>`<button type="button" ${attr("review-tab:"+q.id,name)} class="${name===tab?"current":""}" aria-pressed="${name===tab}" aria-label="${name}"><span aria-hidden="true">${i+1}</span> ${name}</button>`).join("")}</nav><div class="panel-body stack" data-scroll="review-inspector-${h(q.id)}">${panel}</div>${footer?`<div class="review-actions">${footer}</div>`:""}</section>`;
}
export function settings(s) {
  const items=["Benutzeroberfläche","Archiv und Dateiverarbeitung","Erkennung und Scanaufbereitung","Instrumente und Notation","Druckvorlagen","Benutzer und Berechtigungen","Sicherung und Betrieb","Technische Diagnose"];
  const active=s.settingsTab;
  let content;
  if (active==="Instrumente und Notation") {
    content=`<div ${splitAttrs(s,"catalog")}><section class="surface stack"><div class="section-head"><h2>Mitglieder</h2>${button("Mitglied anlegen","member-edit","",{glyph:"plus"})}</div>
      ${membersGrid(s)}</section>${splitDivider(s,"catalog")}
      <section class="surface stack"><h2>Stimmenkatalog</h2><div class="table-wrap" style="max-height:55vh">${voices.map(v=>`<p style="padding:5px 0"><strong>${h(v.name)}</strong><br>${h(editions(v.id).join(" / "))}</p>`).join("")}</div></section></div>`;
  } else if (active==="Druckvorlagen") {
    content=`<section class="surface stack"><h2>Druckvorlagen</h2><p>Gemeinsame Vorlage für die Druckvorschau. Physische Drucker sind zurückgestellt.</p>
      ${s.printTemplates.map(t=>`<div class="inline"><strong>${h(t.name)}</strong><span class="chip">${h(t.layout)}</span><span>${t.profile?"Ränder gerade / ungerade":t.margin+" pt Rand"}</span>${button("Öffnen","template-edit",t.id)}</div>`).join("")}${button("Druckvorlage anlegen","template-edit","",{glyph:"plus"})}${link("Gemischten Druckbogen ansehen","szenario/I","print","btn")}</section>`;
  } else if (active==="Technische Diagnose") {
    content=`<section class="surface stack"><h2>Lokale Demonstration</h2><p>OCR-Laufzeit fehlt in der Demo. Erkennungsbelege stammen aus festgelegten Beispielen.</p>
      ${s.queue.filter(q=>errors.includes(q.status)).map(q=>task(q.name,q.evidence,"eingang/"+q.id+"?filter=Probleme","warning",status(q.status))).join("")}
      <p>NAS- und Windows-Freigaben, Dateirechte sowie Jobwiederanlauf werden im Produktionssystem geprüft.</p></section>`;
  } else if (active==="Benutzeroberfläche") {
    content=`<div class="setting-grid"><section class="surface stack"><h2>Ansicht und Bedienung</h2><p>Der Modus beeinflusst Dichte und Bedienhinweise. Die Auswahl im Arbeitsbereich bleibt erhalten.</p>
      ${select("Erlebnismodus","mode",["Einfach","Standard","Experte"].map(x=>[x,x]),s.mode)}
      <p><kbd class="key">/</kbd> Suche · <kbd class="key">←</kbd> <kbd class="key">→</kbd> PDF · <kbd class="key">Alt + Pfeil</kbd> Prüfliste</p>
      ${button("Seitenleiste umschalten","collapse-rail","",{glyph:"panel"})}</section>
      <section class="surface stack"><h2>Demodaten und Rückmeldung</h2><p>Änderungen bleiben in diesem Browserprofil auf diesem Port gespeichert.</p>${button("Rückmeldung erfassen","feedback","",{glyph:"help"})}${button("Rückmeldungen exportieren","feedback-export","",{glyph:"export",disabled:!s.feedback.length})}${button("Demo zurücksetzen","reset","",{kind:"danger"})}</section></div>`;
  } else {
    const copy={
      "Archiv und Dateiverarbeitung":["RAW → Prüfung → CLEAN","Indizierung und Demo-Zuordnung folgen dem RAW-Ordner. CLEAN-Veröffentlichung und Hashvergleich sind in dieser Oberfläche simuliert."],
      "Erkennung und Scanaufbereitung":["Belege und Derivate","Kopfzeilenvergleich und Wiederanlauf verwenden feste Erkennungsbeispiele. Ausschnitte und Scanvorschau verändern echte PDF-Seiten der Demo."],
      "Benutzer und Berechtigungen":["Archivistenkonto","Die Oberfläche zeigt die Sicht eines Archivisten. Die Produktionsrechte gelten für Freigabe, Exporte und technische Diagnose. Der Darstellungsmodus ändert keine Berechtigung."],
      "Sicherung und Betrieb":["Lokale Betriebsgrenzen","Die Demo schreibt keine Dateien in das Archiv. Browserdaten können zurückgesetzt werden. NAS-Sicherung, Windows-Dateirechte und Wiederherstellung werden im bestehenden System behandelt."],
    }[active];
    content=`<section class="surface stack"><h2>${h(copy[0])}</h2><p>${h(copy[1])}</p>${active.startsWith("Archiv")?button("Demo-Importverlauf","sessions"):""}</section>`;
  }
  return heading("Betrieb", "Einstellungen", "Arbeitsplatz, musikalische Stammdaten und technische Hinweise.") +
    `<div class="project-context">${tabs(items,active,"settings-tab")}<div class="project-content">${content}</div></div>`;
}
export function addWork(s, values, existing) {
  const work={...(existing || {id:id(),missing:[],pdf:"a4",version:1}),
    title:values.title.trim(),composer:values.composer.trim(),arranger:values.arranger.trim(),
    genre:values.genre,tags:values.tags.trim(),duration:values.duration};
  if(existing) s.works[s.works.indexOf(existing)]=work;
  else s.works.unshift(work);
  return work;
}
