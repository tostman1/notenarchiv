import {fixtures, pdfSizes} from "./data.mjs";

const clean = value => String(value).normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .replace(/[^\x20-\x7e]/g, "-").replace(/[\\()]/g, "\\$&");
const text = (value, x, y, size = 10, font = "F1") =>
  `BT /${font} ${size} Tf 1 0 0 1 ${x} ${y} Tm (${clean(value)}) Tj ET\n`;
const line = (x, y, a, b) => `${x} ${y} m ${a} ${b} l S\n`;
const circle = (x, y, r = 3) => `${x-r} ${y} m ${x-r} ${y+r} ${x+r} ${y+r} ${x+r} ${y} c ${x+r} ${y-r} ${x-r} ${y-r} ${x-r} ${y} c f\n`;

function staff(left, y, width, seed, bass) {
  let ops = "0.12 G 0.10 g 0.53 w\n";
  for (let j = 0; j < 5; j++) ops += line(left, y + j * 5, left + width, y + j * 5);
  ops += text(bass ? "F" : "G", left + 6, y + 1, 21, "F2") + text("4", left + 24, y + 11, 12, "F2") + text("4", left + 24, y + 1, 12, "F2");
  const spacing = (width - 51) / 24;
  for (let i = 0; i < 24; i++) {
    const x = +(left + 43 + i * spacing).toFixed(2);
    const step = ((i * 3 + seed * 5 + Math.floor(i / 5)) % 10);
    const pitch = y - 2.5 + step * 2.5;
    const up = pitch < y + 10;
    const stem = +(x + (up ? 3 : -3)).toFixed(2);
    ops += circle(x, pitch) + line(stem, pitch, stem, pitch + (up ? 22 : -22));
    if (i % 6 === 5 || i === 23) ops += line(+(x + spacing / 2).toFixed(2), y, +(x + spacing / 2).toFixed(2), y + 20);
    if (i % 8 === 0) ops += text(i % 16 ? "mf" : "f", x, y - 20, 10, "F2");
    if (step === 0) ops += line(x - 5, y - 3, x + 5, y - 3);
    if (i % 11 === 6) ops += text(">", x - 2, y + 30, 8, "F2");
  }
  return ops + line(left + width, y, left + width, y + 20);
}

function music(fixture, page, width, height, title = fixture.title) {
  const part = fixture.scan ? "Posaune 1 in C" : fixture.bass ? "Euphonium in C" : "Floete 1 in C";
  const count = height > 700 ? 8 : height > 550 ? 6 : 3;
  const left = width * .085;
  let ops = "";
  if (fixture.scan) ops += `0.95 0.94 0.89 rg 0 0 ${width} ${height} re f 0.85 0.82 0.77 rg 0 0 16 ${height} re f 1 .017 -.017 1 10 -5 cm\n`;
  ops += "0.10 g\n" + text(part, left, height - 43, 10) +
    text(title, Math.max(left, width / 2 - title.length * 5.5), height - 77, 26, "F2") +
    text("Blasorchester  /  Probestimme", left, height - 105, 10) +
    text("Synthetische Notengravur", width - left - 108, height - 43, 9);
  for (let i = 0; i < count; i++) {
    const y = Math.round(height - 174 - i * ((height - 215) / count));
    ops += staff(left, y, width - left * 2, fixture.seed + page * 2 + i, fixture.bass || fixture.scan);
  }
  return ops;
}

function scoreMusic(f, page, width, height, title = f.title) {
  const names=["Floete", "Oboe", "Klarinette I", "Klarinette II", "Altsaxofon", "Trompete I", "Trompete II", "Horn", "Tenorhorn", "Posaune", "Euphonium", "Tuba"];
  let ops=text(title, Math.max(50,width/2-title.length*6),height-62,26,"F2")+
    text(page<3?"I. Eroeffnung":page<5?"II. Mittelteil":"III. Finale",width*.1,height-102,14,"F2");
  const count=f.score, spacing=Math.min(100,(height-190)/count), compact=count>=8;
  const left=width*.17, right=width*.92, step=compact?5:6;
  for(let block=0;block<(compact?1:2);block++){
    const top=height-158-block*(count*spacing+40);
    for(let i=0;i<count;i++){
      const y=Math.round(top-i*spacing);
      if(y<55)break;
      ops+=text(count<=4?["Holz","Blech","Bass","Schlagwerk"][i]:names[i],15,y+step,9)+staff(left,y,right-left,f.seed+page+i+block,i>=count-3);
      if(i===count-1)ops+=line(left,y,left,Math.round(top+20));
    }
  }
  return ops;
}
export function source(key, page = 1, title) {
  const f = fixtures[key];
  const [width, height] = pdfSizes[f.format];
  let ops = "";
  if (f.score) {
    ops=scoreMusic(f,page,width,height,title);
  } else if (f.scoreMixed) {
    ops=scoreMusic({...f,score:10},page,width/2,height,"Alpenfanfare · Partitur")+
      `q 1 0 0 1 ${width/2} 0 cm\n`+music(f,page,width/2,height,"Alpenfanfare · Floete 1")+"Q\n";
  } else if (f.combined) {
    for (let i = 0; i < 2; i++) {
      const part = i ? { ...f, bass: true, seed: f.seed + 2 } : f;
      ops += `q 1 0 0 1 ${i * width / 2} 0 cm\n` +
        music(part, page, width / 2, height, i ? "Alpenfanfare · Satz II" : "Feldzeichen · Satz I") + "Q\n";
    }
  } else if (f.booklet) {
    const first = f.bass ? (page===1 ? 1 : (page-2)*5+2) : (page - 1) * 5 + 1;
    ops = text(f.title, 27, height - 37, 22, "F2") + text("Seite " + page, width - 65, height - 37, 9);
    const available = f.bass && page === 1 ? 1 : 5;
    for (let i = 0; i < available && first + i <= 125; i++) {
      const y = height - 112 - i * 95;
      ops += text("Stueck " + (first + i) + "   " + (i % 2 ? "Rundmarsch" : "Aufbruch"), 30, y + 35, 12, "F2") +
        staff(30, y, width - 60, f.seed + first + i, f.bass);
    }
  } else {
    ops = music(f, page, width, height, title);
  }
  return {width, height, ops};
}

export function encode(pages) {
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    `<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_, i) => (5 + i * 2) + " 0 R").join(" ")}] >>`,
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Times-Bold >>",
  ];
  for (const [i, p] of pages.entries()) {
    objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${p.width} ${p.height}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${6+i*2} 0 R >>`);
    objects.push(`<< /Length ${p.ops.length} >>\nstream\n${p.ops}endstream`);
  }
  let file = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((value, i) => {
    offsets.push(file.length);
    file += `${i+1} 0 obj\n${value}\nendobj\n`;
  });
  const start = file.length;
  file += `xref\n0 ${offsets.length}\n0000000000 65535 f \n` +
    offsets.slice(1).map(offset => String(offset).padStart(10, "0") + " 00000 n \n").join("") +
    `trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`;
  return new TextEncoder().encode(file);
}
export function fixturePdf(key) {
  const f = fixtures[key];
  if (f.broken) return new TextEncoder().encode("Invalid demo PDF");
  return encode(Array.from({length: f.pages}, (_, i) => source(key, i + 1)));
}
export function place(p, x, y, width, height, margin = 0) {
  const zoom = Math.min((width - 2 * margin) / p.width, (height - 2 * margin) / p.height);
  return `q\n${zoom} 0 0 ${zoom} ${x + (width - p.width * zoom) / 2} ${y + (height - p.height * zoom) / 2} cm\n${p.ops}Q\n`;
}
export function crop(p, bounds) {
  const [x, y, w, h] = bounds;
  const width = Math.round(p.width * w / 100);
  const height = Math.round(p.height * h / 100);
  const originX = -p.width * x / 100;
  const originY = -p.height * (100 - y - h) / 100;
  return {width, height, ops: `q\n0 0 ${width} ${height} re W n\n1 0 0 1 ${originX} ${originY} cm\n${p.ops}Q\n`};
}
export function textPage(title, lines, width = 595, height = 842) {
  return {width, height, ops: "0.14 g\n" + text(title, 35, height - 52, 23, "F2") +
    lines.slice(0, Math.floor((height - 100) / 17)).map((item, i) => text(item, 35, height - 85 - i * 17, 11)).join("")};
}
export function printPlan(groups, preset, margin = 14) {
  const pages = [];
  function sheet(group, pack, width, height, label, cols = 1) {
    const rows = Math.ceil(pack.length / cols);
    const x = width / cols, y = height / rows;
    const ops = pack.map((p, i) => place(p, (i % cols) * x, height - (Math.floor(i / cols) + 1) * y, x, y, margin)).join("");
    pages.push({width, height, label, title: group.title, inputs: pack.length, ops});
  }
  for (const group of groups) {
    const content = group.pages;
    if(content.length>1&&content.every(p=>p.width===420&&p.height===595)&&
      ["A5 · Schnittstapel","A5 · gefalztes Heft"].includes(preset)){
      const blank={width:420,height:595,ops:""};
      const start=pages.length;
      if(preset==="A5 · Schnittstapel"){
        const half=Math.ceil(content.length/2);
        for(let i=0;i<half;i++)sheet(group,[content[i],content[i+half]||blank],842,595,"A4 · Schnittstapel",2);
      } else {
        const last=Math.ceil(content.length/4)*4-1;
        for(let i=0;i<=last/2;i+=2){
          sheet(group,[content[last-i]||blank,content[i]||blank],842,595,"A4 · Falzbogen",2);
          sheet(group,[content[i+1]||blank,content[last-i-1]||blank],842,595,"A4 · Falzbogen",2);
        }
        pages[start].duplexBreakBefore=true;
      }
      continue;
    }
    for (let i = 0; i < content.length;) {
      const p = content[i];
      if (group.score) {
        const target=preset==="Partitur · A4 skaliert" ? [595,842] : preset==="Partitur · Sonderformat 240 × 320" ? [680,907] : [p.width,p.height];
        const scaled=target[0]!==p.width||target[1]!==p.height;
        if(!scaled)pages.push({...p,label:"Partitur · Originalformat",title:group.title,inputs:1});
        else sheet(group,[p],...target,"Partitur · proportional skaliert");
        i++;continue;
      }
      if (p.width === 1191 && p.height === 842) {
        sheet(group, [p], p.width, p.height, "A3 · Originalbogen"); i++; continue;
      }
      if (preset === "Marschbuch 170 × 120") {
        sheet(group, [p], 482, 340, "170 × 120 mm"); i++; continue;
      }
      const a5 = p.width === 420 && p.height === 595;
      const a4 = p.width === 595 && p.height === 842;
      const size = a5 && preset === "A5 · 4 auf A3" ? 4 : a5 && preset === "A5 · 2 auf A4" ? 2 : 1;
      const pack = content.slice(i, i + size);
      const incompatible=pack.findIndex(q=>q.width!==p.width||q.height!==p.height);
      if(incompatible>=0)pack.splice(incompatible);
      if (a5 && size > 1) {
        sheet(group, pack, size === 4 ? 1191 : 842, size === 4 ? 842 : 595, preset, 2); i += pack.length; continue;
      }
      const next = content[i + 1];
      if (!group.auxiliary && a4 && next?.width === 595 && next.height === 842 && preset === "Gemischt") {
        sheet(group, [p, next], 1191, 842, "A3 · 2 × A4", 2); i += 2; continue;
      }
      sheet(group, [p], p.width, p.height, a4 ? "A4 · Einzelblatt" : a5 ? "A5 · Einzelblatt" : "Originalformat");
      i++;
    }
  }
  return pages;
}
