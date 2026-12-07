import * as pdfjs from "/vendor/build/pdf.mjs";
import {button, h, tool, select, search, normalized, attr} from "./ui.mjs";
import {fixturePdf,isRegionFixture} from "./pdf.mjs";

pdfjs.GlobalWorkerOptions.workerSrc = "/vendor/build/pdf.worker.mjs";
const cache = new Map(), pending = new WeakMap(), scroll = new Map();
const urlFor = key => "/media/" + encodeURIComponent(key) + ".pdf";
function documentFor(key, bytes) {
  if (bytes) return pdfjs.getDocument({data: bytes.slice(), standardFontDataUrl: "/vendor/standard_fonts/", wasmUrl: "/vendor/wasm/"});
  if (!cache.has(key)) {
    if (cache.size >= 6) {
      const oldest = cache.keys().next().value;
      cache.get(oldest).destroy().catch(() => {});
      cache.delete(oldest);
    }
    cache.set(key,pdfjs.getDocument({url: urlFor(key), standardFontDataUrl: "/vendor/standard_fonts/", wasmUrl: "/vendor/wasm/"}));
  }
  return cache.get(key);
}
export async function sourceCanvas(key,number){
  const pdf=await documentFor(key).promise, page=await pdf.getPage(number);
  const size=page.getViewport({scale:1});
  const viewport=page.getViewport({scale:640/Math.max(size.width,size.height)});
  const canvas=document.createElement("canvas");
  canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
  await page.render({canvas,viewport}).promise;
  return canvas;
}
export async function sourceText(key){
  const pdf=await documentFor(key).promise;
  return (await (await pdf.getPage(1)).getTextContent()).items.map(item=>item.str).filter(Boolean);
}
export async function pageRegionText(bytes,points){
  const loading=documentFor("",bytes);
  try{
    const pdf=await loading.promise, page=await pdf.getPage(1), size=page.getViewport({scale:1});
    const text=await page.getTextContent();
    return text.items.flatMap(item=>{
      if(!item.str?.trim())return [];
      const [a,b,c,d,left,bottom]=item.transform, advance=Math.hypot(a,b)||1;
      const top=100*(1-bottom/size.height);
      const inside=(x,y)=>points.every(([ax,ay],i)=>{
        const [bx,by]=points[(i+1)%points.length];
        return (bx-ax)*(y-ay)-(by-ay)*(x-ax)>=0;
      });
      const x=100*left/size.width, y=top-50*item.height/size.height;
      return inside(x,y)&&inside(x+100*item.width*a/(advance*size.width),y-100*item.width*b/(advance*size.height))?
        [{text:item.str.trim(),top,height:Math.hypot(c,d)}]:[];
    });
  }finally{await loading.destroy().catch(()=>{});}
}
export function viewer(key, id, state, opts = {}) {
  const v = state.pages[id] || {};
  const page = v.page || 1, total = opts.total || v.numPages || 1;
  const paging=opts.paging||{page,total,action:"pdf-step",target:id};
  if (!key) return `<div class="document-error"><strong>Quelle fehlt</strong><p>Die Vorschau ist erst nach erneuter Bereitstellung verfügbar.</p></div>`;
  return `<section class="viewer ${opts.expanded ? "viewer-expanded" : ""}" aria-label="PDF-Vorschau" data-viewer="${h(id)}" data-pdf="${h(key)}" data-fit="${h(opts.fit || "page")}" data-can-rotate="${opts.canRotate!==false}" ${opts.paging?`data-page-action="${h(paging.action)}" data-page-target="${h(paging.target)}"`:""}>
    <div class="viewer-bar"><span class="viewer-label">${h(opts.label || "Notenblatt")}</span>
      <div class="viewer-controls">
        ${opts.hidePaging?"":`${tool("Vorherige Seite","left",paging.action,paging.target+":-1",paging.page<=1)}
        <span class="page-count" aria-label="Seite">${paging.page} / ${paging.total}</span>
        ${tool("Nächste Seite","right",paging.action,paging.target+":1",paging.page>=paging.total)}`}
        ${select("Darstellung","zoom:" + id,[["page","Ganze Seite"],["reading","Lesebreite"],["width","Seitenbreite"],["125","125 %"],["175","175 %"]],v.zoom || opts.fit || "page")}
        ${opts.canRotate===false?"":tool("Ansicht im Uhrzeigersinn drehen","rotate","pdf-rotate",id)}
        ${tool("Seitenübersicht","list","pdf-thumbs",id,total < 2)}
        ${tool("PDF-Text durchsuchen","search","pdf-text",id)}
        ${tool(opts.expanded ? "Vorschau verkleinern" : "Vorschau vergrößern","expand","pdf-expand",opts.expandId||id)}
      </div>
    </div>
    ${v.textSearch ? `<div class="pdf-text-search">
      ${search("PDF-Text","pdfQuery:"+id,v.query,"Text in dieser PDF …")}
      <span class="pdf-text-results" role="status">${v.query?"Text wird geprüft …":"Textsuche über die lesbare PDF-Textschicht"}</span>
      </div>` : ""}
    ${v.thumbs ? `<div class="thumb-strip" aria-label="Seitenübersicht">${Array.from({length: total},(_, i) => {
      const n=i+1;
      return `<button class="btn page-thumb" ${attr("pdf-page",id+":"+n)} aria-label="Seite ${n}" aria-pressed="${n===page}">
        ${Math.abs(n-page)<=2?`<canvas data-thumbnail="${n}" aria-hidden="true"></canvas>`:""}<span>${n}</span></button>`;
    }).join("")}</div>` : ""}
    <div class="paper-area" tabindex="0" aria-label="Dokumentfläche, Pfeiltasten zum Blättern">
      <div class="paper-frame"><canvas role="img" aria-label="Gerendertes Notenblatt, Seite ${paging.page}"></canvas>${opts.overlay || ""}</div>
      <p class="pdf-message" role="status">PDF wird geladen …</p>
    </div>
    ${opts.footer ? `<div class="viewer-foot">${opts.footer}</div>` : ""}
  </section>`;
}
async function drawExtras(section,doc,settings,id) {
  for(const canvas of section.querySelectorAll("[data-thumbnail]")){
    if(!canvas.isConnected)break;
    const page=await doc.getPage(Number(canvas.dataset.thumbnail));
    const natural=page.getViewport({scale:1});
    const viewport=page.getViewport({scale:Math.min(46/natural.width,58/natural.height)});
    canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
    await page.render({canvas,viewport}).promise;
  }
  const results=section.querySelector(".pdf-text-results");
  if(!results||!settings.query)return;
  const query=normalized(settings.query.trim());
  if(!query){results.textContent="Suchbegriff eingeben.";return;}
  const matches=[];
  for(let n=1;n<=Math.min(doc.numPages,36)&&section.isConnected;n++){
    const page=await doc.getPage(n);
    const text=await page.getTextContent();
    if(normalized(text.items.map(item=>item.str||"").join(" ")).includes(query))matches.push(n);
  }
  results.innerHTML=matches.length ? matches.map(n=>button("Seite "+n,"pdf-page",id+":"+n)).join("") :
    "Keine Treffer in der PDF-Textschicht.";
}
async function renderRegionThumbnails(root,generated) {
  for(const canvas of root.querySelectorAll("[data-region-thumb]")){
    if(!canvas.isConnected)continue;
    const bytes=generated[canvas.dataset.regionThumb]?.bytes;
    const loading=documentFor(canvas.dataset.regionThumb,bytes);
    try {
      const doc=await loading.promise;
      const page=await doc.getPage(Number(canvas.dataset.sourcePage));
      if(!canvas.isConnected)continue;
      const [x,y,w,h]=canvas.dataset.bounds.split(",").map(n=>Number(n)/100);
      const full=page.getViewport({scale:1});
      const viewport=page.getViewport({scale:Math.min(96/(full.width*w),120/(full.height*h))});
      canvas.width=Math.ceil(viewport.width*w);
      canvas.height=Math.ceil(viewport.height*h);
      await page.render({canvas,viewport,transform:[1,0,0,1,-viewport.width*x,-viewport.height*y]}).promise;
      canvas.dataset.thumbReady="true";
    } catch {
      canvas.hidden=true;
    } finally {
      if(bytes)await loading.destroy().catch(()=>{});
    }
  }
}
export async function renderViewers(root, state, generated) {
  void renderRegionThumbnails(root,generated);
  for (const section of root.querySelectorAll("[data-viewer]")) {
    const id = section.dataset.viewer, key = section.dataset.pdf, settings = state.pages[id] || {};
    const area = section.querySelector(".paper-area"), frame = section.querySelector(".paper-frame");
    const canvas = frame.querySelector("canvas"), status = section.querySelector(".pdf-message");
    const bytes = generated[key]?.bytes||(isRegionFixture(key)?fixturePdf(key):null);
    const token = {};
    pending.set(section, token);
    const loading = documentFor(key, bytes);
    try {
      const doc = await loading.promise;
      if (!section.isConnected || pending.get(section) !== token) continue;
      const controls=section.querySelector(".viewer-controls");
      const number = Math.max(1, Math.min(doc.numPages, settings.page || 1));
      const count=controls.querySelector(".page-count");
      if(count&&!section.dataset.pageAction){
        count.textContent=number+" / "+doc.numPages;
        controls.querySelector('[aria-label="Vorherige Seite"]').disabled=number<=1;
        controls.querySelector('[aria-label="Nächste Seite"]').disabled=number>=doc.numPages;
      }
      controls.querySelector('[aria-label="Seitenübersicht"]').disabled=doc.numPages<2;
      if(state.pages[id])state.pages[id].numPages=doc.numPages;
      else state.pages[id]={numPages:doc.numPages};
      section.dispatchEvent(new CustomEvent("pdfrenderdata",{bubbles:true,detail:{id,total:doc.numPages}}));
      const page = await doc.getPage(number);
      const rotation = section.dataset.canRotate==="false"?0:settings.rotation||0;
      const natural = page.getViewport({scale: 1, rotation});
      const width = Math.max(area.clientWidth - 40, 100), height = Math.max(area.clientHeight - 36, 100);
      const fit=settings.zoom || section.dataset.fit;
      const base=fit==="width" ? width/natural.width : fit==="reading" ? Math.min(width,365)/natural.width :
        Math.min(width/natural.width,height/natural.height);
      const scale = base * (Number(settings.zoom) ? Number(settings.zoom) / 100 : 1);
      const viewport = page.getViewport({scale, rotation});
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.ceil(viewport.width * dpr);
      canvas.height = Math.ceil(viewport.height * dpr);
      frame.style.width = viewport.width + "px";
      frame.style.height = viewport.height + "px";
      await page.render({canvas, viewport, transform: [dpr,0,0,dpr,0,0]}).promise;
      if (!section.isConnected || pending.get(section) !== token) continue;
      status.hidden = true;
      frame.classList.add("ready");
      await drawExtras(section,doc,settings,id);
      const position = scroll.get(id + ":" + key + ":" + number);
      if (position) { area.scrollTop = position.top; area.scrollLeft = position.left; }
      area.addEventListener("scroll", () => scroll.set(id + ":" + key + ":" + number,{top:area.scrollTop,left:area.scrollLeft}),{passive:true});
    } catch (error) {
      if (!section.isConnected || pending.get(section) !== token) continue;
      status.textContent = "Diese PDF kann nicht geöffnet werden. Prüfe, ob die Quelle vollständig und lesbar ist.";
      status.classList.add("error");
    } finally {
      if (bytes) await loading.destroy().catch(() => {});
    }
  }
}
