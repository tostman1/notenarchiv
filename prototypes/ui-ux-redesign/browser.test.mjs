import assert from "node:assert/strict";
import {access,mkdir} from "node:fs/promises";
import {chromium} from "playwright-core";

const base=process.env.NOTENARCHIV_PROTO_URL||"http://127.0.0.1:4177/";
const candidates=[
  process.env.NOTENARCHIV_BROWSER,
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
].filter(Boolean);
let executablePath;
for(const path of candidates){try{await access(path);executablePath=path;break;}catch{}}
const browser=await chromium.launch({executablePath,headless:true});
const errors=[];
const screenshots=new URL("./screenshots/",import.meta.url);
await mkdir(screenshots,{recursive:true});
const ready=page=>page.locator(".paper-frame.ready canvas").first().waitFor();
const action=(page,key,value)=>page.locator('[data-act="'+key+'"]'+(value===undefined?"":'[data-value="'+value+'"]'));
const field=(page,key)=>page.locator('[data-key="'+key+'"]');
const scen=(page,letter)=>page.goto(base+"#szenario/"+letter);
const capture=(page,name)=>page.screenshot({path:new URL(name+".png",screenshots).pathname.replace(/^\/(?=[A-Za-z]:)/,""),animations:"disabled",fullPage:false,style:"#notice { visibility:hidden }"});
const count=(page,pattern)=>page.getByText(pattern,{exact:false}).filter({visible:true}).first().waitFor();
const can=locator=>locator.first().isEnabled();
const editor=page=>page.locator("dialog");

async function test(name,steps) {
  const context=await browser.newContext({viewport:{width:1366,height:768},acceptDownloads:true});
  const page=await context.newPage();
  page.on("pageerror",error=>errors.push(name+": "+error.message));
  page.on("console",message=>{if(message.type()==="error")errors.push(name+": "+message.text());});
  page.setDefaultTimeout(7500);
  try{await steps(page);console.log("PASS "+name);}
  catch(error){console.error(errors,await page.locator("body").innerText().then(x=>x.slice(0,1300)));await capture(page,"failure");throw error;}
  finally{await context.close();}
}
try {
  await test("Archive search, PDF canvas, keyboard, layout and persistence",async page=>{
    await page.goto(base);await ready(page);
    assert.ok(await page.locator("table tbody tr").count()>=96);
    assert.ok(await page.locator("canvas").first().evaluate(canvas=>canvas.width>100&&canvas.height>100&&canvas.getContext("2d").getImageData(0,0,canvas.width,canvas.height).data.some((v,i)=>i%4===0&&v<110)));
    assert.equal(await page.locator("html").getAttribute("lang"),"de");
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(()=>document.activeElement.textContent.trim()),"Zum Arbeitsbereich");
    await page.locator(".skip").blur();
    await capture(page,"01-archiv-standard");
    await action(page,"pdf-thumbs","arc-w0").click();
    await page.locator("canvas[data-thumbnail='1']").waitFor();
    await action(page,"pdf-thumbs","arc-w0").click();
    await action(page,"pdf-text","arc-w0").click();
    await field(page,"pdfQuery:arc-w0").fill("Abend am See");
    await page.locator(".pdf-text-results button").first().waitFor();
    await action(page,"pdf-text","arc-w0").click();

    await page.locator(".paper-area").focus();await page.keyboard.press("ArrowRight");
    await count(page,"2 / 2");
    await field(page,"query").fill("Bergwärts");
    await page.getByRole("button",{name:"Bergwärts",exact:true}).click();
    await field(page,"mode").selectOption("Experte");
    await page.reload();await ready(page);
    assert.equal(await field(page,"mode").inputValue(),"Experte");
    assert.equal(await field(page,"query").inputValue(),"Bergwärts");
    await page.setViewportSize({width:1920,height:1080});await ready(page);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await capture(page,"02-archiv-experte");
    await page.setViewportSize({width:780,height:900});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  });
  await test("A, C, F and K — visual inspection gate, batch, missing voice, modes",async page=>{
    await scen(page,"F");await action(page,"matrix-recover","q1").click();
    await ready(page);
    assert.equal(await can(action(page,"confirm-one","q1")),false);
    await field(page,"reviewVoice:q1").selectOption("27");
    await field(page,"mode").selectOption("Einfach");await field(page,"mode").selectOption("Standard");
    await field(page,"mode").selectOption("Experte");
    assert.equal(await field(page,"reviewVoice:q1").inputValue(),"27");
    await ready(page);
    assert.ok(await action(page,"confirm-one","q1").evaluate(el=>el.getBoundingClientRect().bottom<=innerHeight));
    await capture(page,"03-sichtpruefung");
    await action(page,"inspect","q1").click();await action(page,"confirm-one","q1").click();
    await page.getByRole("link",{name:"Zur Projektmatrix"}).click();
    await action(page,"matrix-missing").click();
    await action(page,"matrix-cell","summer-s0:m0").click();
    await count(page,"Bestätigte Demo-Ausgabe");
    await scen(page,"C");await ready(page);await action(page,"inspect","q3").click();
    await action(page,"review-check","q3").check();
    await page.keyboard.press("Alt+ArrowRight");
    await page.getByRole("heading",{name:"IMG_0424.pdf"}).waitFor();
    await ready(page);await action(page,"inspect","q4").click();await action(page,"review-check","q4").check();
    await action(page,"batch-confirm").click();
    await count(page,"2 geprüfte Zuordnung(en)");
  });
  await test("B, J and L — PDF regions, booklet, corrupt input and recovery",async page=>{
    await scen(page,"B");await ready(page);
    await field(page,"region:q2:left:w").fill("43");
    await field(page,"region:q2:left:w").press("Tab");
    await action(page,"region-preview","q2").click();
    await ready(page);
    await count(page,"Entwurf · logische Seiten");
    await action(page,"region-save","q2").click();
    await count(page,"Demo-Revision gespeichert");
    await scen(page,"J");await ready(page);
    await action(page,"booklet-go","w12").click();await count(page,"18 / 25");
    await field(page,"archiveVoice").selectOption("27");
    await action(page,"booklet-go","w12").click();await count(page,"19 / 26");
    await action(page,"booklet-index","w12").click();
    await editor(page).locator('[data-key="title"]').fill("Marsch im Heft");
    await editor(page).getByRole("button",{name:"Speichern"}).click();
    await count(page,"Marsch im Heft");
    await scen(page,"L");await count(page,"Diese PDF kann nicht geöffnet werden");
    await action(page,"recover","q5").click();
    await page.locator('[data-key="reviewFilter"]').selectOption("Alle");
    await action(page,"review-open","q5").click();await ready(page);
    await action(page,"review-tab:q5","Scanaufbereitung").click();
    await field(page,"profile:q5").selectOption("scan");
    await page.locator(".preview-pair .paper-frame.ready").nth(1).waitFor();
    await action(page,"derivative-create","q5").click();
    await page.getByRole("button",{name:"Derivat visuell freigeben"}).click();
  });
  await test("D, E, H — project creation, compatibility, reserves, replacement and large matrix",async page=>{
    await scen(page,"D");await editor(page).waitFor();
    await editor(page).locator('[data-key="title"]').fill("Marschbuch Test");
    await editor(page).getByRole("button",{name:"Speichern"}).click();
    await page.getByRole("heading",{name:"Marschbuch Test"}).waitFor();
    await action(page,"slot-add","w1").click();await action(page,"slot-reserve").click();
    await action(page,"project-tab","Teilnehmende").click();await action(page,"participant-add","m0").click();
    await action(page,"project-tab","Vorprüfung & Export").click();
    await action(page,"output-create").click();await ready(page);
    await scen(page,"E");
    await field(page,"cellVoice").selectOption("0");
    assert.equal(await can(action(page,"matrix-save")),false);
    await field(page,"cellVoice").selectOption("28");
    await field(page,"cellNotation").selectOption("B · Violinschlüssel");
    await action(page,"matrix-save").click();await count(page,"Persönliche Positionswahl");
    await scen(page,"H");await action(page,"slot-add","w0").click();
    await count(page,"Werk an derselben Position ersetzt");
    await page.goto(base+"#projekte/large/matrix");
    await count(page,"Personen 1–6 / 54");
    assert.ok(await page.locator(".matrix tbody button").count()<=120);
    await action(page,"matrix-col","1").click();await count(page,"Personen 7–12 / 54");
    await capture(page,"04-grosse-matrix");
  });
  await test("G and I — historical excerpt, mixed PDF, downloads",async page=>{
    await scen(page,"G");await ready(page);await count(page,"Exakter historischer Bezug");
    const downloaded=page.waitForEvent("download");
    await action(page,"download-generated").click();
    const file=await downloaded;
    const stream=await file.createReadStream();
    const bytes=[];for await(const chunk of stream)bytes.push(chunk);
    assert.match(Buffer.concat(bytes).subarray(0,8).toString(),/^%PDF/);
    await scen(page,"I");await ready(page);
    await count(page,"A3 · Originalbogen");await count(page,"A3 · 2 × A4");await count(page,"A4 · Einzelblatt");await count(page,"A5 · Einzelblatt");
    await capture(page,"05-druckvorschau");
    await field(page,"printLayout").selectOption("A5 · gefalztes Heft");
    await ready(page);
    const pagePick=field(page,"sheetPage:print-demo");
    const folded=await pagePick.locator("option").filter({hasText:"Falzbogen"}).first().getAttribute("value");
    assert.ok(folded);
    await pagePick.selectOption(folded);await count(page,"A4 · Falzbogen");
    await field(page,"printLayout").selectOption("A5 · Schnittstapel");
    await ready(page);
    const cut=await pagePick.locator("option").filter({hasText:"Schnittstapel"}).first().getAttribute("value");
    assert.ok(cut);await pagePick.selectOption(cut);await count(page,"A4 · Schnittstapel");
  });
  await test("M through P — score sources, correction, conductors and historical duplex",async page=>{
    await scen(page,"M");await ready(page);
    await field(page,"scoreMovement:score-view-score-a").selectOption("3");await count(page,"3 / 5");
    await field(page,"scoreEdition:w1").selectOption("score-b");
    await action(page,"score-prefer","w1").click();await count(page,"Bevorzugte Ausgabe");
    const corpus=await page.request.get(base+"corpus-manifest.json");
    const originals=(await corpus.json()).filter(row=>row.status==="external unmodified original");
    for(const entry of originals){
      await field(page,"realScore").selectOption(entry.id);await ready(page);
      assert.ok(await page.locator(".page-count").textContent().then(x=>Number(x.split("/")[1])>=2));
      if(entry.id==="loyalLegion"){
        for(let i=0;i<3;i++)await page.getByRole("button",{name:"Nächste Seite",exact:true}).click();
        await count(page,"4 / 12");await ready(page);
      }
      await action(page,"pdf-expand","real-"+entry.id).click();
      await field(page,"zoom:real-"+entry.id).selectOption("page");await ready(page);
      await capture(page,"06-"+entry.id);
      await action(page,"pdf-expand","real-"+entry.id).click();
    }
    await scen(page,"N");await ready(page);
    await field(page,"reviewRole:q9").selectOption("Partitur");await field(page,"reviewScoreType:q9").selectOption("Vollpartitur");
    assert.equal(await field(page,"reviewVoice:q9").count(),0);
    await ready(page);await action(page,"inspect","q9").click();await action(page,"confirm-one","q9").click();
    await scen(page,"F");await action(page,"matrix-recover","q1").waitFor();
    await scen(page,"O");await ready(page);await count(page,"Partiturbereich");
    await field(page,"regionScoreType:q10:score-left").selectOption("Kurzpartitur");
    await action(page,"region-preview","q10").click();await ready(page);
    await scen(page,"P");await count(page,"Partituren vollständig");
    await action(page,"score-choice","dir-1").click();await editor(page).locator('[data-key="edition"]').selectOption("score-a");
    await editor(page).getByRole("button",{name:"Übernehmen"}).click();
    await action(page,"score-output").click();
    await field(page,"output:layout").selectOption("Partitur · A4 skaliert");
    assert.equal(await can(action(page,"output-create")),false);
    await action(page,"score-scale-ack").check();
    assert.equal(await can(action(page,"output-create")),true);
    await field(page,"output:layout").selectOption("Partitur · Originalformat");
    await action(page,"output-create").click();await ready(page);
    await page.getByLabel("Vorschauseite").selectOption("3");await ready(page);
    await capture(page,"07-dirigiermappe");
    await page.goto(base+"#ausgaben");
    await action(page,"history-open").first().click();await ready(page);
    await field(page,"historySheet").selectOption("2");await ready(page);await count(page,"1 / 2");
    await page.getByRole("button",{name:"Nächste Seite",exact:true}).click();await count(page,"2 / 2");
    await field(page,"historySlot").selectOption("dir-1");
    await field(page,"historyReplacement").selectOption("score-c");await count(page,"Unvereinbar für den historischen Bogen");
    await page.goto(base+"#projekte/conductor/liste");await action(page,"slot-replace","dir-1").click();await action(page,"slot-add","w0").click();
    await action(page,"project-tab","Partituren").click();await count(page,"Gespeicherte Wahl passt nicht");
  });
  await test("Feedback export, reset and read-only source fixture",async page=>{
    await page.goto(base);await ready(page);
    await action(page,"feedback").click();
    await editor(page).locator("textarea").fill("Die Notenbreite passt im Standardmodus.");
    await editor(page).getByRole("button",{name:"Lokal speichern"}).click();
    await page.goto(base+"#einstellungen");
    const downloaded=page.waitForEvent("download");
    await action(page,"feedback-export").click();
    const file=await downloaded;
    const stream=await file.createReadStream();
    const chunks=[];for await(const chunk of stream)chunks.push(chunk);
    const data=JSON.parse(Buffer.concat(chunks).toString());
    assert.equal(data[0].route,"archiv");
    assert.equal(data[0].mode,"Standard");
    const fixture=await page.request.get(base+"media/a3.pdf");
    const original=await fixture.body();
    await action(page,"reset").click();await editor(page).getByRole("button",{name:"Demodaten zurücksetzen"}).click();
    await ready(page);
    const restored=await page.request.get(base+"media/a3.pdf");
    assert.deepEqual(await restored.body(),original);
  });
  assert.deepEqual(errors,[]);
  console.log("Browser console: 0 errors; 7 suites passed");
} finally {await browser.close();}
