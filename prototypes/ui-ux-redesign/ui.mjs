import {voices, editions} from "./data.mjs";

export const h = value => String(value ?? "").replace(/[&<>"']/g, c =>
  ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"}[c]));
const glyphs = {
  home: "M3 11 12 4l9 7v9h-6v-6H9v6H3z", archive: "M4 5h16v4H4z M6 9v11h12V9 M10 13h4",
  inbox: "M3 7l3-3h12l3 3v12H3z M3 13h5l2 3h4l2-3h5", projects: "M3 7h7l2 2h9v10H3z M3 7V5h7l2 2h7",
  export: "M5 10v10h14V10 M12 3v12m-4-4 4 4 4-4", settings: "M4 7h16M4 12h16M4 17h16 M8 5v4m8 1v4m-5 1v4",
  search: "M10 4a6 6 0 1 1 0 12 6 6 0 0 1 0-12m5 11 5 5", panel: "M4 5h16v14H4z M9 5v14",
  book: "M3 5h7l2 2 2-2h7v13h-7l-2 2-2-2H3z M12 7v13",
  plus: "M12 5v14M5 12h14", left: "m14 6-6 6 6 6", right: "m10 6 6 6-6 6",
  down: "m6 9 6 6 6-6", up: "m6 15 6-6 6 6", more: "M5 12h.1m7 0h.1m7 0h.1",
  expand: "M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5",
  check: "m5 12 5 5 9-10", file: "M6 3h8l4 4v14H6z M14 3v5h4 M9 12h6m-6 4h6",
  layers: "m3 9 9-5 9 5-9 5z M3 13l9 5 9-5m-18 4 9 5 9-5",
  undo: "M9 4 4 9l5 5M4 9h10a5 5 0 0 1 0 10h-3", bolt: "M13 2 5 13h6l-1 9 9-12h-6z",
  help: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18m-2 6a2 2 0 1 1 3 2c-1 .4-1 1-1 2m0 3h.1",
  note: "M9 17V5l10-2v12 M9 17c0 3-6 4-6 1s6-4 6-1m10-2c0 3-6 4-6 1s6-4 6-1",
  list: "M8 6h12M8 12h12M8 18h12M4 6h.1m-.1 6h.1m-.1 6h.1", menu: "M4 6h16M4 12h16M4 18h16",
  bell: "M6 10a6 6 0 0 1 12 0v5l2 2H4l2-2z M10 20h4", rotate: "M20 12a8 8 0 1 1-2.34-5.66 M18 3v4h-4",
  warning: "M12 4 3 20h18z M12 10v4m0 3h.1", close: "m6 6 12 12M18 6 6 18", print: "M7 8V3h10v5 M7 17H3V8h18v9h-4 M7 14h10v7H7z",
};
export const icon = key => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${glyphs[key] || glyphs.file}"/></svg>`;
export const attr = (action, value = "") => `data-act="${h(action)}" data-value="${h(value)}"`;
const sortDirections = ["asc","desc"];
export function cycleSort(current,key){
  const [col,direction]=String(current||"").split(":");
  return col!==key?key+":asc":direction==="asc"?key+":desc":"";
}
export const tablePrefs=(s,id)=>s.forms.tables?.[id]||{};
export function tableGrid(s,id,columns,rows,{label="Tabelle",maxHeight="56vh",rowAttrs=()=>"",searchable=true,sortable=true,limit}={}){
  const prefs=tablePrefs(s,id), needle=normalized(prefs.query);
  const filtered=rows.filter(row=>(!needle||columns.some(col=>col.value&&normalized(col.value(row)).includes(needle)))&&
    columns.every(col=>!prefs.facets?.[col.id]||String(col.value(row))===prefs.facets[col.id]));
  const [sortKey,direction]=String(prefs.sort||"").split(":");
  const order=columns.find(col=>col.id===sortKey);
  if(sortable&&order?.value&&sortDirections.includes(direction))filtered.sort((a,b)=>{
    const x=order.value(a),y=order.value(b), compare=typeof x==="number"&&typeof y==="number"?x-y:
      String(x??"").localeCompare(String(y??""),"de",{numeric:true,sensitivity:"base"});
    return direction==="desc"?-compare:compare;
  });
  const facets=columns.filter(col=>col.facet).map(col=>{
    const values=[...new Set(rows.map(col.value).map(String).filter(Boolean))].sort((a,b)=>a.localeCompare(b,"de"));
    return select(col.label,"gridFacet:"+id+":"+col.id,[["","Alle"],...values.map(v=>[v,v])],prefs.facets?.[col.id]||"");
  }).join("");
  const displayed=limit?filtered.slice(0,limit):filtered;
  return `<div class="stack" data-grid="${h(id)}">
    ${searchable||facets?`<div class="toolbar grid-toolbar">${searchable?search(label+" filtern","gridSearch:"+id,prefs.query,"Tabelle filtern …"):""}${facets}</div>`:""}
    <div class="table-wrap" data-scroll="grid-${h(id)}" style="max-height:${h(maxHeight)}"><table class="data-table workspace-grid" aria-label="${h(label)}">
    <colgroup>${columns.map(col=>`<col data-width-grid="${h(col.id)}" style="width:${Number(prefs.widths?.[col.id])||col.width||135}px">`).join("")}</colgroup>
    <thead><tr>${columns.map(col=>{
      const active=col.id===sortKey&&sortDirections.includes(direction);
      return `<th scope="col" ${sortable&&col.value?`aria-sort="${active?(direction==="asc"?"ascending":"descending"):"none"}"`:""}>
      ${sortable&&col.value?`<button type="button" class="sort-head" ${attr("grid-sort",id+":"+col.id)}>${h(col.label)}${active?(direction==="asc"?" ↑":" ↓"):""}</button>`:h(col.label)}
      <button class="resize-column" type="button" data-resize-grid="${h(col.id)}" aria-label="Spaltenbreite ${h(col.label)} ändern" title="Ziehen oder Pfeiltasten · Doppelklick für automatische Breite"></button></th>`;
    }).join("")}</tr></thead>
    <tbody>${displayed.map(row=>`<tr ${rowAttrs(row)}>${columns.map(col=>`<td data-grid-cell="${h(col.id)}">${col.cell?col.cell(row):h(col.value(row))}</td>`).join("")}</tr>`).join("")}
    ${displayed.length?"":`<tr><td colspan="${columns.length}">Keine passenden Einträge</td></tr>`}</tbody></table></div></div>`;
}
export function splitAttrs(s,key){
  return `class="split adjustable-split" data-adjustable-split="${h(key)}" style="--workspace-split:${Number(s.forms.splitWidths?.[key])||64}%"`;
}
export function splitDivider(s,key,label="Breite des linken Bereichs"){
  return `<div class="pane-divider" role="separator" aria-label="${h(label)}" aria-orientation="vertical"
    aria-valuemin="28" aria-valuemax="78" aria-valuenow="${Number(s.forms.splitWidths?.[key])||64}" tabindex="0" data-resize-split="${h(key)}"></div>`;
}
export function button(label, action, value = "", opts = {}) {
  const {kind = "", glyph, disabled, pressed} = opts;
  return `<button type="button" class="btn ${kind}" ${attr(action, value)} ${disabled ? "disabled" : ""} ${pressed === undefined ? "" : `aria-pressed="${pressed}"`}>${glyph ? icon(glyph) : ""}${h(label)}</button>`;
}
export const tool = (label, glyph, action, value = "", disabled = false) => `<button type="button" class="btn icon-only" title="${h(label)}" aria-label="${h(label)}" ${attr(action, value)} ${disabled ? "disabled" : ""}>${icon(glyph)}</button>`;
export const link = (label, route, glyph, style = "") => `<a class="${style}" href="#${h(route)}">${glyph ? icon(glyph) : ""}${h(label)}</a>`;
export function status(label, tone) {
  const color = tone || (["Bereit", "Vollständig", "Freigegeben", "Geprüft", "Aktiv"].includes(label) ? "good" :
    ["Konflikt", "Teilstimmen fehlen", "Fehlt", "Unklar", "Dublette", "Sichtprüfung offen"].includes(label) ? "warn" :
    ["Fehler", "Quelle fehlt", "Unterbrochen", "Unvereinbar"].includes(label) ? "bad" : "neutral");
  return `<span class="status ${color}"><span></span>${h(label)}</span>`;
}
export const tabs = (items, active, action) => `<div class="tabs">${items.map(item =>
  `<button type="button" ${attr(action,item)} class="${item === active ? "current" : ""}" ${item === active ? 'aria-current="true"' : ""}>${h(item)}</button>`).join("")}</div>`;
export const option = (value, label, active) => `<option value="${h(value)}" ${String(active) === String(value) ? "selected" : ""}>${h(label)}</option>`;
export const select = (label, key, options, value, extra = "") => `<label class="field"><span>${h(label)}</span><select data-key="${h(key)}" ${extra}>${options.map(([id, name]) => option(id, name, value)).join("")}</select></label>`;
export const input = (label, key, value, opts = {}) => `<label class="field ${opts.className || ""}"><span>${h(label)}</span><input type="${opts.type || "text"}" data-key="${h(key)}" value="${h(value)}" ${opts.placeholder ? `placeholder="${h(opts.placeholder)}"` : ""} ${opts.min === undefined ? "" : `min="${opts.min}" max="${opts.max}"`} ${opts.step===undefined?"":`step="${opts.step}"`}></label>`;
export const search = (label, key, value, placeholder = label) => `<label class="search">${icon("search")}<input type="search" data-key="${h(key)}" aria-label="${h(label)}" placeholder="${h(placeholder)}" value="${h(value)}"></label>`;
export const voiceSelect = (key, voice, label = "Stimme") => select(label, key, [["", "Bitte auswählen"], ...voices.map(v => [v.id,v.name])], voice);
export const notationSelect = (key, voice, notation) => select("Ausgabe / Notation", key, editions(voice).map(n => [n,n]), notation);
export const empty = (title, help, action = "") => `<div class="empty">${icon("archive")}<strong>${h(title)}</strong><p>${h(help)}</p>${action}</div>`;
export const heading = (lead, title, caption, actions = "") => `<div class="page-head"><div>${lead ? `<div class="eyebrow">${h(lead)}</div>` : ""}<h1>${h(title)}</h1>${caption ? `<p>${h(caption)}</p>` : ""}</div><div class="actions">${actions}</div></div>`;
export const duration = value => {const [m,s] = String(value).split(":").map(Number); return m * 60 + (s || 0);};
export const normalized = value => String(value ?? "").normalize("NFD").replace(/\p{Diacritic}/gu,"").toLowerCase();
