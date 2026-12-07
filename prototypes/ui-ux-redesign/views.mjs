import {fixtures, voices, editions, scenarios, id} from "./data.mjs";
import {encode, crop, source} from "./pdf.mjs";
import {viewer} from "./viewer.mjs";
import {archiveScores,reviewRole,regionRole,mixedRegions} from "./scores.mjs";
import {h, icon, button, tool, link, status, tabs, select, input, search, voiceSelect, notationSelect, empty, heading, normalized, duration, attr} from "./ui.mjs";

const workOptions = s => [["","Werk auswählen"], ...s.works.map(w => [w.id,w.title])];
const archiveTabs = ["Stimmen", "Partituren", "Werk & Metadaten", "Herkunft", "Verwendung"];
const reviewTabs = ["Zuordnung", "Regionen", "Scanaufbereitung"];
export const openCount = s => s.queue.filter(q => q.status !== "Freigegeben").length;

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
export function launcher() {
  return heading("Prototyp", "Szenarien", "Jedes Szenario öffnet einen Arbeitsstand. Änderungen wirken in der gesamten Demo.") +
    `<div class="scenario-grid">${scenarios.map(([key,title,desc])=>`<a href="#szenario/${key}" class="surface" id="szenario-${key}"><span class="eyebrow">Szenario ${key}</span><strong>${h(title)}</strong><p>${h(desc)}</p><span class="inline">Öffnen ${icon("right")}</span></a>`).join("")}</div>`;
}
export function archiveRows(s) {
  const f = s.filter;
  const query = normalized(f.query);
  return s.works.filter(w => (!query || normalized([w.title,w.genre,w.tags,w.composer,w.arranger].join(" ")).includes(query)) &&
    (!f.genre || w.genre === f.genre) && (!f.availability || (f.availability === "missing") === Boolean(w.missing.length)) &&
    (!f.duration || (f.duration === "short") === (duration(w.duration) < 180)))
    .sort((a,b) => f.sort === "duration" ? duration(a.duration)-duration(b.duration) :
      f.sort === "composer" ? a.composer.localeCompare(b.composer,"de") : a.title.localeCompare(b.title,"de",{numeric:true}));
}
export function archive(s) {
  const rows=archiveRows(s), current=s.works.find(w=>w.id===s.archiveId);
  const f=s.filter, genres=[...new Set(s.works.map(w=>w.genre))].sort();
  const columns = f.columns || s.mode === "Experte";
  const selected = rows.filter(w=>s.chosen.includes(w.id));
  const top = heading("", "Notenarchiv", "Werke, Ausgaben und vorhandene Stimmen an einem Ort.",
    button("Ansicht", "archive-options","",{glyph:"settings",pressed: f.options || false}) +
    button("Werk anlegen","work-edit","",{kind:"primary",glyph:"plus"}));
  const tools = `<div class="toolbar">
    ${search("Archiv durchsuchen","query",f.query,"Titel, Komponist oder Stichwort …")}
    ${select("Gattung","genre",[["","Alle Gattungen"],...genres.map(g=>[g,g])],f.genre)}
    ${select("Bestand","availability",[["","Alle Bestände"],["complete","Vollständig"],["missing","Teilstimmen fehlen"]],f.availability)}
    ${f.options || s.mode === "Experte" ? select("Spieldauer","duration",[["","Beliebig"],["short","Unter 3 min"],["long","Ab 3 min"]],f.duration) : ""}
    ${f.options ? button(columns ? "Weniger Spalten" : "Mehr Spalten","archive-columns","",{glyph:"list"}) : ""}
    ${(f.query || f.genre || f.availability || f.duration) ? button("Filter zurücksetzen","filter-reset","",{kind:"ghost"}) : ""}
    ${button(s.showPdf ? "Vorschau ausblenden" : "Vorschau einblenden","toggle-preview","",{glyph:"panel",kind:"push"})}
    </div>`;
  return top + `<p class="simple-guide info">Suche zuerst ein Werk. Wähle anschließend im Detail die Stimme, deren Noten du sehen möchtest.</p>` + tools +
    `<div class="stage ${s.showPdf ? "" : "stage-no-viewer"}">
      <section class="list-panel" aria-label="Werkliste">
        <header class="panel-head flex results-header"><div><h2>Werke <span class="chip">${rows.length}</span></h2></div>
        ${select("Sortierung","sort",[["title","Titel A–Z"],["composer","Komponist"],["duration","Spieldauer"]],f.sort)}</header>
        <div class="table-wrap" data-scroll="archive-results">
        ${rows.length ? `<table class="data-table"><thead><tr><th><input type="checkbox" data-act="archive-all" aria-label="Alle sichtbaren Werke auswählen" ${selected.length===rows.length?"checked":""}></th>
        <th scope="col">Werk / Komponist</th><th scope="col">Gattung</th><th scope="col" class="optional-col ${columns?"force":""}">Dauer</th><th scope="col">Bestand</th></tr></thead><tbody>
        ${rows.map(w=>`<tr class="${w.id===s.archiveId?"active":""}">
          <td><input type="checkbox" ${attr("archive-check",w.id)} aria-label="${h(w.title)} auswählen" ${s.chosen.includes(w.id)?"checked":""}></td>
          <td><button class="record" ${attr("archive-work",w.id)}>${h(w.title)}</button><small>${h(w.composer)}</small></td>
          <td>${h(w.genre)}</td><td class="optional-col ${columns?"force":""}">${h(w.duration)}</td>
          <td>${status(w.missing.length ? "Teilstimmen fehlen" : "Vollständig")}</td>
        </tr>`).join("")}</tbody></table>` : empty("Keine passenden Werke","Passe Suchbegriff oder Filter an.",button("Filter zurücksetzen","filter-reset"))}
        </div><footer class="panel-foot"><span>${rows.length} von ${s.works.length} Werken${selected.length ? " · " + selected.length + " ausgewählt":""}</span>
        ${selected.length ? button("Zum Projekt hinzufügen","archive-add",selected.map(w=>w.id).join(","),{glyph:"plus"}) : `<span class="expert-callout"><kbd class="key">/</kbd> Suche</span>`}</footer>
      </section>
      ${current ? archiveDetail(s,current) : `<div class="detail-panel">${empty("Kein Werk gewählt","Wähle ein Werk aus der Liste.")}</div>`}
    </div>`;
}
function archiveDetail(s,w) {
  const voice=voices[s.archiveVoice] || voices[0];
  const key=w.approved?.[voice.id]?.pdf || (w.pdf==="booklet" && voice.id >= 27 ? "bookletBass" : w.pdf);
  const fixture=fixtures[key], missing=w.missing.includes(voice.id), viewerId="arc-"+w.id;
  const notation=s.tabs["notation:"+w.id] || w.preferred?.[voice.id] || editions(voice.id)[0];
  const collection=w.pdf==="booklet";
  const indexed=w.bookletEntries?.[(voice.id>=27?"bass":"upper")+":"+Number(s.forms.bookletNumber||87)];
  let detail;
  if (s.archiveTab==="Partituren") {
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
    <div class="section-head"><h2>${h(w.title)}</h2>${tool("Werkdaten bearbeiten","more","work-edit",w.id)}</div>
    <p>${h(w.composer)}${w.arranger?" · Arr. "+h(w.arranger):""} · ${h(w.genre)}</p>
    <div class="detail-meta">${status(w.missing.length ? "Teilstimmen fehlen" : "Vollständig")}${collection ? '<span class="chip">Sammlung</span>' : '<span class="chip">Blasorchester</span>'}<span class="chip">${h(w.duration)} min</span></div></header>
    ${tabs(archiveTabs,s.archiveTab,"archive-tab")}${detail}</section>`;
}
const errors = ["Fehler","Quelle fehlt","Unterbrochen"];
export function filteredQueue(s) {
  return s.queue.filter(q=>s.reviewFilter === "Alle" ||
    (s.reviewFilter === "Offen" && q.status !== "Freigegeben") ||
    (s.reviewFilter === "Unklar" && ["Konflikt","Unklar","Dublette"].includes(q.status)) ||
    (s.reviewFilter === "Probleme" && errors.includes(q.status)) || q.status === s.reviewFilter);
}
export function review(s, generated) {
  const list=filteredQueue(s);
  const q=list.find(v=>v.id===s.reviewId) ?? list[0];
  const guide = s.reviewReturn ? `<p class="info" style="margin-bottom:9px">Fehlende Projektstimme ergänzen. Nach der Freigabe kannst du zur bisherigen Projektansicht zurückkehren.</p>` :
    '<p class="simple-guide info">Notenblatt ansehen, Vorschlag prüfen und bei Bedarf berichtigen. Danach die Sichtprüfung festhalten und die Zuordnung bestätigen.</p>';
  const projectReturn=s.reviewReturn ? link(s.reviewReturn.endsWith("/partituren")?"Zu den Projektpartituren":"Zur Projektmatrix",s.reviewReturn,"left","btn") : "";
  const top = heading("Bearbeitung", "Eingang und Prüfung", "Quellen sichten, musikalisch zuordnen und für das Demo-Archiv freigeben.",
    projectReturn + button("Importverlauf","sessions","",{glyph:"list"}) + button("RAW-Quellen indizieren","import","",{kind:"primary",glyph:"inbox"}));
  const filter = select("Warteschlange","reviewFilter",["Offen","Alle","Unklar","Probleme","Freigegeben"].map(x=>[x,x]),s.reviewFilter);
  const batch=s.checked.filter(key=>s.queue.find(v=>v.id===key && v.inspected && v.status!=="Freigegeben")).length;
  return top + guide + `<div class="toolbar">${filter}${s.mode==="Experte"?'<span class="chip">Alt + ← / → · Dokument wechseln</span>':""}${batch ? button(batch+" geprüfte Dokumente bestätigen","batch-confirm","",{kind:"primary",glyph:"check"}) : ""}</div>
  <div class="stage review-stage">
    <aside class="review-queue" aria-label="Prüfliste"><header class="panel-head"><h2>Prüfliste <span class="chip">${list.length}</span></h2><p>Sichtprüfung je Version</p></header>
    <div class="queue-lines" data-scroll="queue">${list.map(item=>`<button class="queue-item ${item.id===q?.id?"active":""}" ${attr("review-open",item.id)}><strong>${h(item.name)}</strong>${status(item.inspected && item.status!=="Freigegeben"?"Geprüft":item.status)}</button>`).join("") || empty("Prüfliste leer","Wähle eine andere Ansicht oder starte eine Indizierung.")}</div>
    <footer class="panel-foot"><span>${openCount(s)} offen</span>${link("Bearbeitungsstatus","einstellungen/Technische%20Diagnose","bolt","btn ghost")}</footer></aside>
    ${q ? reviewDetail(s,q,list,generated) : `<div class="review-center">${empty("Kein Dokument ausgewählt","Sobald ein Dokument vorliegt, siehst du hier das Notenblatt.")}</div>`}
    </div>`;
}
export function regionsFor(s,q) {
  return s.drafts[q.id]?.regions || (q.pdf==="scoreMixed" ? mixedRegions(q) : q.pdf==="combined" ? [
    {id:"left",page:1,x:4,y:3,w:44,h:90,label:"Linke Hälfte",voice:q.voice,work:"w7"},
    {id:"right",page:1,x:52,y:3,w:44,h:90,label:"Rechte Hälfte",voice:27},
  ] : []);
}
function reviewDetail(s,q,list,generated) {
  const ix=list.findIndex(a=>a.id===q.id), f=fixtures[q.pdf], tab=s.tabs["review:"+q.id] || "Zuordnung";
  const draft=s.drafts[q.id] || {}, selected=draft.selected || regionsFor(s,q)[0]?.id;
  const regions=regionsFor(s,q);
  const region=regions.find(r=>r.id===selected);
  const page=s.pages["review-"+q.id]?.page || 1;
  const evidence=draft.evidence ? '<div class="region-overlay"><div class="region" style="left:7%;top:3%;width:86%;height:13%;pointer-events:none">Kopfzeile</div></div>' : "";
  const overlay=tab==="Regionen" ? `<div class="region-overlay ${draft.drawing?"draw":""}" data-region-frame="${h(q.id)}">${regions.filter(r=>r.page===page).map(r=>
    `<button class="region" style="left:${r.x}%;top:${r.y}%;width:${r.w}%;height:${r.h}%" ${attr("region-select",q.id+":"+r.id)} aria-pressed="${selected===r.id}" aria-label="${h(r.label)} auswählen">${h(r.label)}</button>`).join("")}</div>` : evidence;
  const inspectable=q.pdf && !f?.broken && !errors.includes(q.status) && q.status!=="Freigegeben";
  const ready=inspectable && Boolean(q.work) && q.role!=="Unklar" && (q.role==="Partitur"?Boolean(q.scoreType):q.voice!=="");
  let panel, center, footer="";
  if (tab==="Regionen" && f && !f.broken) {
    const chosen=region ? `<div class="stack"><strong>${h(region.label)} · Seite ${region.page}</strong>
      ${select("Werk der Region","regionWork:"+q.id+":"+region.id,workOptions(s),region.work||q.work)}
      ${regionRole(q,region)}
      ${region.role!=="Partitur"?voiceSelect("regionVoice:"+q.id+":"+region.id,region.voice,"Musikalische Stimme"):""}
      <div class="setting-grid">${[["x","Links"],["y","Oben"],["w","Breite"],["h","Höhe"]].map(([key,l])=>input(l+" (%)","region:"+q.id+":"+region.id+":"+key,region[key],{type:"number",min:0,max:100})).join("")}</div>
      <div class="actions">${button("Nach oben","region-order",q.id+":"+region.id+":-1")}${button("Nach unten","region-order",q.id+":"+region.id+":1")}${button("Entfernen","region-remove",q.id+":"+region.id,{kind:"danger"})}</div></div>` : "<p>Zeichne eine Region oder füge die ganze Seite hinzu.</p>";
    panel=`<h3>Logische Seitenfolge</h3><p class="info">Regionen sind ein lokaler Entwurf. Die Quelldatei bleibt vollständig erhalten.</p>
      <div class="actions">${button(draft.drawing?"Zeichnen beenden":"Region zeichnen","region-draw",q.id,{pressed:!!draft.drawing})}
      ${button("Ganze Seite","region-full",q.id,{glyph:"plus"})}${button("Halbieren","region-split",q.id)}${button("Auswahl vereinen","region-merge",q.id,{disabled:regions.filter(r=>r.page===page).length<2})}</div>
      ${regions.map((r,i)=>button((i+1)+". "+r.label+" · S. "+r.page,"region-select",q.id+":"+r.id,{pressed:selected===r.id})).join("")}
      ${chosen}<div class="actions">${button("Rückgängig","region-undo",q.id,{glyph:"undo",disabled:!draft.undo?.length})}
      ${button(draft.segmentPreview?"Original ansehen":"Folge vorschauen","region-preview",q.id,{glyph:"book",disabled:!regions.length})}</div>
      ${draft.segmentApproved?status("Demo-Revision gespeichert","good"):""}
      ${draft.segmentPreview ? button("Folge als Demo-Revision speichern","region-save",q.id,{kind:"primary",glyph:"check",disabled:regions.some(r=>!(r.work||q.work)||(r.role==="Partitur"?!r.scoreType:r.voice===""))}) : ""}`;
    if(draft.segmentPreview && regions.length) {
      const key="segments-"+q.id, pages=regions.map(r=>crop(source(q.pdf,r.page),[r.x,r.y,r.w,r.h]));
      generated[key]={bytes:encode(pages)};
      const segId="seg-"+q.id;
      center=viewer(key,segId,s,{label:"Entwurf · logische Seiten",total:pages.length,expanded:s.expanded===segId});
    }
  } else if (tab==="Scanaufbereitung" && f && !f.broken) {
    const contrast=draft.contrast || 100, deskew=draft.deskew || 0, border=draft.border || 0;
    const processed="enh-"+q.id;
    const p0=source(q.pdf,page), p={...p0};
    const rad=deskew * Math.PI / 180, co=Math.cos(rad), si=Math.sin(rad);
    const tx=p.width/2-(p.width/2*co-p.height/2*si), ty=p.height/2-(p.width/2*si+p.height/2*co);
    p.ops=`q\n${co} ${si} ${-si} ${co} ${tx} ${ty} cm\n${p.ops}Q\n`.replace(/(-?\d+(?:\.\d+)?)\s+g/g,(m,g)=>Math.max(0,Math.min(1,.5+(Number(g)-.5)*contrast/100)).toFixed(3)+" g");
    generated[processed]={bytes:encode([border ? crop(p,[border,border,100-2*border,100-2*border]) : p])};
    const after=viewer(processed,processed,s,{label:"Nachher · Entwurf",total:1,expanded:s.expanded===processed});
    center=`<div class="preview-pair">${viewer(q.pdf,"review-"+q.id,s,{label:"Vorher",total:f.pages,expanded:s.expanded==="review-"+q.id})}${after}</div>`;
    panel=`<h3>Vorher / Nachher</h3><p class="info">Drehen, Randbeschnitt und Schwarzwert ändern die Vorschau tatsächlich. Schatten- und Rauschkorrektur werden in dieser Demo erläutert.</p>
      ${select("Profil","profile:"+q.id,[["","Manuell"],["soft","Schonend"],["scan","Leicht schiefer Scan"]],draft.profile || "")}
      ${[["deskew","Ausrichtung",deskew,-3,3],["border","Randbeschnitt",border,0,9],["contrast","Schwarzwert",contrast,75,150]].map(([key,lab,v,min,max])=>
        `<label class="range">${lab}<input type="range" min="${min}" max="${max}" value="${v}" data-key="${key}:${q.id}"><output>${v}</output></label>`).join("")}
      <p class="warning-box">Kontrolliere Taktstriche und Vorzeichen am Rand vor der Freigabe eines Derivats.</p>
      ${button("Derivat erzeugen","derivative-create",q.id,{kind:"primary",glyph:"layers"})}
      ${draft.derivative ? `<p>Derivat lokal erzeugt. Die Sichtprüfung ist separat.</p>${button("Derivat visuell freigeben","derivative-approve",draft.derivative,{disabled:!!s.derivatives.find(d=>d.id===draft.derivative)?.approved})}`:""}`;
  } else {
    panel=`<h3>Erkennungsbelege <span class="chip">Simuliert</span></h3>
      <div class="${["Konflikt","Unklar","Dublette",...errors].includes(q.status)?"warning-box":"doc-meta"}">${h(q.evidence)}</div>
      ${f && !f.broken ? button(draft.evidence?"Beleg ausblenden":"Kopfzeile zeigen","review-evidence",q.id,{glyph:"search"}) : ""}
      <div class="section-divider stack"><h3>Musikalische Zuordnung</h3>
      ${select("Werk","reviewWork:"+q.id,workOptions(s),q.work,q.status==="Freigegeben"?"disabled":"")}
      ${reviewRole(q)}
      ${q.role==="Partitur"?"":q.status==="Freigegeben" ? `<p>${h(voices[q.voice]?.name)} · ${h(editions(q.voice)[0])}</p>` : voiceSelect("reviewVoice:"+q.id,q.voice)}
      <p>Quelle: RAW / Demo / ${h(q.name)} · Version 1</p>
      ${s.mode==="Experte"?`<p>Belegart: ${q.pdf==="faint"?"OCR-Demobeleg":"PDF-Text / Demobeleg"} · Regelstand Demo-01</p>`:""}
      </div>`;
    if(inspectable) footer=`<small>Alle Seiten visuell prüfen. Danach Zuordnung bestätigen.</small>${button(q.inspected?"Sichtprüfung festgehalten":"Sichtprüfung festhalten","inspect",q.id,{glyph:"check",disabled:!ready||q.inspected})}
      ${button("Zuordnung bestätigen (Demo)","confirm-one",q.id,{kind:"primary",disabled:!q.inspected||!ready})}
      <div class="actions">${q.inspected?`<label class="inline"><input type="checkbox" ${attr("review-check",q.id)} ${s.checked.includes(q.id)?"checked":""}> Für Stapel</label>`:""}${button("Zurückstellen","defer",q.id,{kind:"ghost",disabled:q.status==="Zurückgestellt"})}</div>`;
    else if(errors.includes(q.status)) footer=button(q.status==="Unterbrochen"?"Verarbeitung wiederaufnehmen (Demo)":"Intakte Demo-Quelle bereitstellen","recover",q.id,{kind:"primary",glyph:"undo"});
  }
  const viewerId="review-"+q.id;
  center ||= viewer(q.pdf,viewerId,s,{label:f?.label || "Originalquelle",total:f?.pages,overlay,expanded:s.expanded===viewerId,footer:"Originalquelle · unverändert"});
  return `<section class="review-center"><div class="panel-head flex"><div><h2>${h(q.name)}</h2><div class="detail-meta">${status(q.status)}</div></div>
    <div class="actions">${tool("Vorheriges Dokument","left","queue-step","-1",ix<=0)}${tool("Nächstes Dokument","right","queue-step","1",ix>=list.length-1)}</div></div>${center}</section>
  <section class="review-tools" aria-label="Prüfwerkzeuge">${tabs(reviewTabs,tab,"review-tab:"+q.id)}<div class="panel-body stack">${panel}</div>${footer?`<div class="review-actions">${footer}</div>`:""}</section>`;
}
export function settings(s) {
  const items=["Benutzeroberfläche","Archiv und Dateiverarbeitung","Erkennung und Scanaufbereitung","Instrumente und Notation","Druckvorlagen","Benutzer und Berechtigungen","Sicherung und Betrieb","Technische Diagnose"];
  const active=s.settingsTab;
  let content;
  if (active==="Instrumente und Notation") {
    content=`<div class="split"><section class="surface stack"><div class="section-head"><h2>Mitglieder</h2>${button("Mitglied anlegen","member-edit","",{glyph:"plus"})}</div>
      <div class="table-wrap" style="max-height:53vh"><table><thead><tr><th>Name</th><th>Projektgruppe / Ensemble</th><th>Reguläre Stimme</th><th>Status</th></tr></thead><tbody>${s.members.map(m=>`<tr><td><button class="record" ${attr("member-edit",m.id)}>${h(m.name)}</button></td><td>${h(m.ensemble)}</td><td>${h(voices[m.voice]?.name)}<small>${h(m.notation)}</small></td><td>${status(m.active?"Aktiv":"Inaktiv")}</td></tr>`).join("")}</tbody></table></div></section>
      <section class="surface stack"><h2>Stimmenkatalog</h2><div class="table-wrap" style="max-height:55vh">${voices.map(v=>`<p style="padding:5px 0"><strong>${h(v.name)}</strong><br>${h(editions(v.id).join(" / "))}</p>`).join("")}</div></section></div>`;
  } else if (active==="Druckvorlagen") {
    content=`<section class="surface stack"><h2>Druckvorlagen</h2><p>Gemeinsame Vorlage für die Druckvorschau. Physische Drucker sind zurückgestellt.</p>
      ${s.printTemplates.map(t=>`<div class="inline"><strong>${h(t.name)}</strong><span class="chip">${h(t.layout)}</span><span>${t.margin} pt Rand</span>${button("Öffnen","template-edit",t.id)}</div>`).join("")}${button("Druckvorlage anlegen","template-edit","",{glyph:"plus"})}${link("Gemischten Druckbogen ansehen","szenario/I","print","btn")}</section>`;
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
