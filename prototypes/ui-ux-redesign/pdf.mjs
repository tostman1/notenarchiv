import {fixtures, pdfSizes, editions} from "./data.mjs";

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
const regionFixtures=new Map();
function addReviewFixture(key,pages,label){
  regionFixtures.set(key,pages);
  fixtures[key]={pages:pages.length,format:pages.map(p=>p.width+"×"+p.height).join("/"),label};
}
export function registerRegionFixtures(drafts){
  for(const key of regionFixtures.keys())delete fixtures[key];
  regionFixtures.clear();
  for(const draft of Object.values(drafts)){
    const whole=draft.wholePublication;
    if(whole)addReviewFixture(whole.key,Array.from({length:fixtures[whole.pdf].pages},(_,i)=>preparedPage(whole.pdf,i+1,whole.settings)),"Freigegebene Demo-Aufbereitung");
    for(const revision of draft.regionRevisions||[]){
      for(const asset of revision.assets){
        if(!asset.published)continue;
        const key=asset.published.pdf;
        const pages=asset.regions.map(r=>regionPage(preparedPage(revision.pdf,r.page,revision.settings),r));
        addReviewFixture(key,pages,"Freigegebener Demo-Ausschnitt");
      }
    }
  }
}
export const isRegionFixture=key=>regionFixtures.has(key);
export function source(key, page = 1, title) {
  if(regionFixtures.has(key))return {...regionFixtures.get(key)[page-1]};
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
export function zipFiles(files) {
  const local=[], central=[];
  let offset=0, directorySize=0;
  for(const {name,bytes} of files){
    const filename=new TextEncoder().encode(name);
    let crc=0xffffffff;
    for(const byte of bytes){
      crc^=byte;
      for(let bit=0;bit<8;bit++)crc=(crc>>>1)^(-(crc&1)&0xedb88320);
    }
    const header=new Uint8Array(30+filename.length), fields=new DataView(header.buffer);
    fields.setUint32(0,0x04034b50,true);
    fields.setUint16(4,20,true);
    fields.setUint16(6,0x800,true);
    fields.setUint16(12,33,true);
    fields.setUint32(14,~crc,true);
    fields.setUint32(18,bytes.length,true);
    fields.setUint32(22,bytes.length,true);
    fields.setUint16(26,filename.length,true);
    header.set(filename,30);
    const record=new Uint8Array(46+filename.length), index=new DataView(record.buffer);
    index.setUint32(0,0x02014b50,true);
    index.setUint16(4,20,true);
    record.set(header.subarray(4,30),6);
    index.setUint32(42,offset,true);
    record.set(filename,46);
    central.push(record);local.push(header,bytes);
    offset+=header.length+bytes.length;
    directorySize+=record.length;
  }
  const end=new Uint8Array(22), fields=new DataView(end.buffer);
  fields.setUint32(0,0x06054b50,true);
  fields.setUint16(8,files.length,true);
  fields.setUint16(10,files.length,true);
  fields.setUint32(12,directorySize,true);
  fields.setUint32(16,offset,true);
  return new Blob([...local,...central,end],{type:"application/zip"});
}
export function fixturePdf(key) {
  const f = fixtures[key];
  if (f.broken) return new TextEncoder().encode("Invalid demo PDF");
  return encode(Array.from({length: f.pages}, (_, i) => source(key, i + 1)));
}
export const paperKinds=[
  ["layout","Layout übernehmen"],["a4","A4 hoch"],["a4-land","A4 quer"],["a5","A5 hoch"],["a5-land","A5 quer"],
  ["a3","A3 quer"],["march","Marschbuch 170 × 120 mm"],["custom","Sonderformat"],
];
export const printEdges=[["none","Keiner"],["left","Links"],["right","Rechts"],["top","Oben"],["bottom","Unten"]];
export const mmToPt=mm=>Number(mm)*72/25.4;
export const ptToMm=pt=>pt*25.4/72;
const papers=Object.fromEntries(Object.entries({a4:[210,297],"a4-land":[297,210],a5:[148,210],"a5-land":[210,148],a3:[420,297],march:[170,120]})
  .map(([kind,dimensions])=>[kind,dimensions.map(mmToPt)]));
const edges=["left","right","top","bottom"];
const mirror={left:"right",right:"left",top:"bottom",bottom:"top"};
const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
export function printProfile(value={}) {
  const num=(key,fallback,min,max)=>{
    const v=value[key];
    return v===""||v==null||!Number.isFinite(Number(v)) ? fallback : clamp(Number(v),min,max);
  };
  return {
    paper:Object.hasOwn(papers,value.paper)||value.paper==="custom"?value.paper:"layout",
    width:num("width",170,60,650),height:num("height",120,60,650),
    ...Object.fromEntries(["odd","even"].flatMap(parity=>edges.map(edge=>{
      const key=parity+edge;
      return [key,num(key,5,0,100)];
    }))),
    binding:edges.includes(value.binding)?value.binding:"none",
    clearance:num("clearance",0,0,100), mirror:value.mirror===true||value.mirror==="true",
  };
}
export function paperSize(kind,value={}){
  return kind==="custom"?[mmToPt(printProfile(value).width),mmToPt(printProfile(value).height)]:papers[kind];
}
function slotMargins(profile,number,legacyMargin){
  if(!profile)return Object.fromEntries(edges.map(edge=>[edge,legacyMargin]));
  const parity=number%2?"odd":"even";
  const set=Object.fromEntries(edges.map(edge=>[edge,mmToPt(profile[parity+edge])]));
  const binding=parity==="even"&&profile.mirror?mirror[profile.binding]:profile.binding;
  if(binding&&binding!=="none")set[binding]+=mmToPt(profile.clearance);
  return set;
}
export function placementGeometry(p, slot, margins) {
  const rotation=Number(p.placement?.rotation)||0,radians=-rotation*Math.PI/180;
  const cos=Math.abs(Math.cos(radians))<1e-12?0:Math.cos(radians),sin=Math.abs(Math.sin(radians))<1e-12?0:Math.sin(radians);
  const w=Math.abs(cos)*p.width+Math.abs(sin)*p.height,h=Math.abs(sin)*p.width+Math.abs(cos)*p.height;
  const area={x:slot.x+margins.left,y:slot.y+margins.bottom,width:slot.width-margins.left-margins.right,height:slot.height-margins.top-margins.bottom};
  if(area.width<mmToPt(5)||area.height<mmToPt(5))return {slot,area:null,invalid:true};
  const fit=Math.min(area.width/w,area.height/h),native=p.placement?.sizeBasis==="native";
  const scale=clamp(Number(p.placement?.scale)||100,25,native?300:100)/100;
  const zoom=native?Math.min(fit,scale):fit*scale,width=w*zoom,height=h*zoom;
  const freeX=Math.max(0,area.width-width),freeY=Math.max(0,area.height-height);
  const anchorX=clamp(Number(p.placement?.anchorX??50),0,100),anchorY=clamp(Number(p.placement?.anchorY??50),0,100);
  const box={x:area.x+freeX*anchorX/100,y:area.y+freeY*(1-anchorY/100),width,height};
  const a=cos*zoom,b=sin*zoom,c=-b,d=a;
  const tx=box.x+width/2-(a*p.width+c*p.height)/2,ty=box.y+height/2-(b*p.width+d*p.height)/2;
  return {slot,area,box,freeX,freeY,anchorX,anchorY,zoom,ops:`q\n${a} ${b} ${c} ${d} ${tx} ${ty} cm\n${p.ops}Q\n`};
}
export function place(p, x, y, width, height, margin = 0) {
  if(!p.placement){
    const zoom = Math.min((width - 2 * margin) / p.width, (height - 2 * margin) / p.height);
    return `q\n${zoom} 0 0 ${zoom} ${x + (width - p.width * zoom) / 2} ${y + (height - p.height * zoom) / 2} cm\n${p.ops}Q\n`;
  }
  const rotation=Number(p.placement.rotation||0);
  const radians=-rotation*Math.PI/180, cos=Math.round(Math.cos(radians)), sin=Math.round(Math.sin(radians));
  const rotated=rotation%180!==0;
  const sourceWidth=rotated?p.height:p.width, sourceHeight=rotated?p.width:p.height;
  const fit=Math.min((width-2*margin)/sourceWidth,(height-2*margin)/sourceHeight);
  const unbounded=fit*(Number(p.placement?.scale)||100)/100;
  const zoom=Math.min(unbounded,width/sourceWidth,height/sourceHeight);
  const a=zoom*cos,b=zoom*sin,c=-b,d=a;
  const tx=x+width/2-(a*p.width+c*p.height)/2, ty=y+height/2-(b*p.width+d*p.height)/2;
  return `q\n${a} ${b} ${c} ${d} ${tx} ${ty} cm\n${p.ops}Q\n`;
}
export function crop(p, bounds) {
  const [x, y, w, h] = bounds;
  const width = Math.round(p.width * w / 100);
  const height = Math.round(p.height * h / 100);
  const originX = -p.width * x / 100;
  const originY = -p.height * (100 - y - h) / 100;
  return {width, height, ops: `q\n0 0 ${width} ${height} re W n\n1 0 0 1 ${originX} ${originY} cm\n${p.ops}Q\n`};
}
export function regionPoints(r) {
  return r.points || [[r.x,r.y],[r.x+r.w,r.y],[r.x+r.w,r.y+r.h],[r.x,r.y+r.h]];
}
const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
export function validRegionPoints(points) {
  return points.every((p,i)=>p.every(n=>n>=0&&n<=100) && cross(p,points[(i+1)%4],points[(i+2)%4])>1);
}
export function shiftScanEdge(corners,index,dx,dy){
  const next=(index+1)%4, previous=(index+3)%4, after=(index+2)%4;
  const [a,b]=[corners[index],corners[next]];
  const edge=[b[0]-a[0],b[1]-a[1]];
  const displaced=[a[0]+dx,a[1]+dy];
  function intersection(from,to){
    const vector=[to[0]-from[0],to[1]-from[1]];
    const determinant=vector[0]*edge[1]-vector[1]*edge[0];
    if(Math.abs(determinant)<1e-8)return from;
    const t=((displaced[0]-from[0])*edge[1]-(displaced[1]-from[1])*edge[0])/determinant;
    return [from[0]+t*vector[0],from[1]+t*vector[1]];
  }
  const points=corners.map((point,i)=>i===index?intersection(corners[previous],a):i===next?intersection(b,corners[after]):point);
  return validRegionPoints(points)?points:null;
}
export function notationRegions(regions) {
  return regions.filter(r=>r.purpose!=="evidence");
}
function projection(points,a,b) {
  const values=points.map(p=>p[0]*a+p[1]*b);
  return [Math.min(...values),Math.max(...values)];
}
export function regionOverlap(a,b) {
  if(a.page!==b.page)return false;
  const left=regionPoints(a),right=regionPoints(b);
  return [left,right].every(points=>points.every((p,i)=>{
    const q=points[(i+1)%4], x=q[1]-p[1], y=p[0]-q[0], len=Math.hypot(x,y);
    const l=projection(left,x/len,y/len), r=projection(right,x/len,y/len);
    return Math.min(l[1],r[1])-Math.max(l[0],r[0])>.05;
  }));
}
export function regionBlockers(r,regions,q) {
  const points=regionPoints(r);
  const area=points.reduce((sum,p,i)=>sum+p[0]*points[(i+1)%4][1]-p[1]*points[(i+1)%4][0],0)/2;
  const [x0,x1]=projection(points,1,0),[y0,y1]=projection(points,0,1);
  const issues=[];
  if(!validRegionPoints(points)||area<120||x1-x0<8||y1-y0<7||y1<16)issues.push("Zu klein für die Notenfolge. Als Erkennungsbeleg verwendbar.");
  if(notationRegions(regions).some(other=>other.id!==r.id&&regionOverlap(r,other)))issues.push("Überlappt einen anderen Notenausschnitt auf dieser Seite.");
  if(!(r.work??q.work)||(r.role==="Partitur"?!r.scoreType:r.voice===""||r.voice==null))issues.push("Werk und Stimme oder Partiturart zuordnen.");
  if(r.role!=="Partitur"&&r.notation!==undefined&&!editions(r.voice).includes(r.notation))issues.push("Passende Notation für den Ausschnitt auswählen.");
  return issues;
}
export function regionPage(original,r) {
  let page;
  if(r.points&&validRegionPoints(r.points)){
    const [tl,tr,br,bl]=r.points.map(([x,y])=>[x*original.width/100,(100-y)*original.height/100]);
    const length=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
    const width=Math.max(1,Math.round((length(tl,tr)+length(bl,br))/2));
    const height=Math.max(1,Math.round((length(tl,bl)+length(tr,br))/2));
    function from(u,v){
      return [0,1].map(k=>(tl[k]*(1-u)+tr[k]*u)*(1-v)+(bl[k]*(1-u)+br[k]*u)*v);
    }
    const to=(u,v)=>[width*u,height*(1-v)];
    let ops="";
    const divisions=4;
    for(let x=0;x<divisions;x++)for(let y=0;y<divisions;y++){
      const u=x/divisions,v=y/divisions,n=(x+1)/divisions,m=(y+1)/divisions;
      for(const grid of [[[u,v],[n,v],[u,m]],[[n,v],[n,m],[u,m]]]){
        ops+=mappedTriangle(original,grid.map(p=>from(...p)),grid.map(p=>to(...p)));
      }
    }
    page={width,height,ops};
  } else page=crop(original,[r.x,r.y,r.w,r.h]);
  const turn=(r.rotation||0)%360;
  if(!turn)return page;
  const {width:w,height:h}=page;
  const [width,height]=turn%180===0?[w,h]:[h,w];
  return {width,height,ops:place({...page,placement:{rotation:turn}},0,0,width,height)};
}
export const scanDefaults={deskew:0,border:0,contrast:100,black:0,scale:100,shiftX:0,shiftY:0,
  topLeft:0,topRight:0,bottomLeft:0,bottomRight:0,curve:0,edgeTop:0,edgeBottom:0};
export const scanRanges={
  deskew:[-15,15,.1],scale:[75,125,1],shiftX:[-12,12,.5],shiftY:[-12,12,.5],
  contrast:[60,160,1],black:[-18,18,1],border:[0,10,.5],threshold:[0,100,1],
};
export const tonePresets={
  light:{contrast:110,black:-8,threshold:58},
  balanced:{contrast:100,black:0,threshold:75},
  detail:{contrast:110,black:6,threshold:85},
};
export const scanProfiles={
  soft:{contrast:105},
  scan:{deskew:-1,border:2,contrast:112},
};
export function scanCorners(v){
  if(v.corners&&validRegionPoints(v.corners))return v.corners;
  const {topLeft=0,topRight=0,bottomLeft=0,bottomRight=0,edgeTop=0,edgeBottom=0}=v;
  return [[topLeft,edgeTop],[100-topRight,edgeTop],[100-bottomRight,100-edgeBottom],[bottomLeft,100-edgeBottom]];
}
export function scanValues(draft){
  const values=Object.fromEntries(Object.keys(scanDefaults).map(key=>[key,Number(draft[key]??scanDefaults[key])]));
  return {...values,toneMode:["gray","mono","photo"].includes(draft.toneMode)?draft.toneMode:"color",
    threshold:clamp(Number(draft.threshold??75)||0,0,100),corners:scanCorners({...values,corners:draft.corners})};
}
function mappedTriangle(p,from,to){
  const [a,b,c]=from,[u,v,w]=to;
  const dx=b[0]-a[0],dy=b[1]-a[1],ex=c[0]-a[0],ey=c[1]-a[1],det=dx*ey-dy*ex;
  if(Math.abs(det)<.01)return "";
  const xx=((v[0]-u[0])*ey-(w[0]-u[0])*dy)/det, xy=((w[0]-u[0])*dx-(v[0]-u[0])*ex)/det;
  const yx=((v[1]-u[1])*ey-(w[1]-u[1])*dy)/det, yy=((w[1]-u[1])*dx-(v[1]-u[1])*ex)/det;
  const tx=u[0]-xx*a[0]-xy*a[1],ty=u[1]-yx*a[0]-yy*a[1];
  return `q\n${u.join(" ")} m ${v.join(" ")} l ${w.join(" ")} l h W n\n${xx} ${yx} ${xy} ${yy} ${tx} ${ty} cm\n${p.ops}Q\n`;
}
export function scanPreview(original, drafts){
  const v=scanValues(drafts);
  const adjust=value=>Math.max(0,Math.min(1,.5+(Number(value)-.5)*v.contrast/100-v.black/100)).toFixed(3);
  const number="(-?(?:\\d+(?:\\.\\d*)?|\\.\\d+))";
  const paint=new RegExp(number+"(?:\\s+"+number+"\\s+"+number+")?\\s+(rg|RG|g|G)\\b","g");
  const ops=v.toneMode==="photo"?original.ops:v.toneMode==="color"?original.ops.replace(/(-?\d+(?:\.\d+)?)\s+g\b/g,(_match,g)=>adjust(g)+" g"):
    original.ops.replace(paint,(match,r,g,b,operator)=>{
      if(operator.length===2&&b===undefined)return match;
      const luminance=b===undefined?Number(r):.2126*Number(r)+.7152*Number(g)+.0722*Number(b);
      const gray=adjust(luminance);
      return (v.toneMode==="mono"?Number(Number(gray)>=v.threshold/100):gray)+" "+operator.at(-1);
    });
  const ink={...original,ops};
  const full=[[0,0],[100,0],[100,100],[0,100]];
  if(v.corners.some(([x,y],i)=>x!==full[i][0]||y!==full[i][1]))Object.assign(ink,regionPage(ink,{points:v.corners}));
  const {width,height}=ink;
  const theta=v.deskew*Math.PI/180, size=v.scale/100, co=Math.cos(theta)*size, si=Math.sin(theta)*size;
  const tx=width*(.5+v.shiftX/100)-(width*co-height*si)/2;
  const ty=height*(.5-v.shiftY/100)-(width*si+height*co)/2;
  const result={...ink,ops:`q\n${co} ${si} ${-si} ${co} ${tx} ${ty} cm\n${ink.ops}Q\n`};
  return v.border?crop(result,[v.border,v.border,100-2*v.border,100-2*v.border]):result;
}
export function preparedPage(pdf,number,settings){
  const original=source(pdf,number);
  return settings?.[number]?scanPreview(original,settings[number]):original;
}
export function textPage(title, lines, width = 595, height = 842) {
  return {width, height, ops: "0.14 g\n" + text(title, 35, height - 52, 23, "F2") +
    lines.slice(0, Math.floor((height - 100) / 17)).map((item, i) => text(item, 35, height - 85 - i * 17, 11)).join("")};
}
export function contentsOptions(value={}){
  return {
    paper:Object.hasOwn(papers,value.paper)?value.paper:"auto",
    orientation:["portrait","landscape"].includes(value.orientation)?value.orientation:"auto",
    columns:["1","2"].includes(String(value.columns))?String(value.columns):"auto",
    fontSize:value.fontSize&&Number.isFinite(Number(value.fontSize))?clamp(Number(value.fontSize),8,22):0,
  };
}
function contentsPaper(snapshot){
  const profile=snapshot.profile;
  const paper=paperSize(profile?.paper,profile);
  if(paper)return paper;
  if(snapshot.projectType==="Marschbuch"||snapshot.layout==="Marschbuch 170 × 120")return papers.march;
  if(snapshot.layout==="A5 · 2 auf A4"||snapshot.layout==="A5 · gefalztes Heft"||snapshot.layout==="A5 · Schnittstapel")return papers["a4-land"];
  if(snapshot.layout==="A5 · 4 auf A3")return papers.a3;
  if(snapshot.layout==="Partitur · Sonderformat 240 × 320")return [mmToPt(240),mmToPt(320)];
  return papers.a4;
}
function contentsTextWidth(value){
  return [...clean(value)].reduce((width,char)=>width+(" .,:;!'ijlI|".includes(char)?.34:"MW@%".includes(char)?1.03:"m".includes(char)?.85:.73),0);
}
function takeContentsLine(value,maxWidth){
  if(contentsTextWidth(value)<=maxWidth)return [value,""];
  let i=1;
  while(i<value.length&&contentsTextWidth(value.slice(0,i+1))<=maxWidth)i++;
  const space=value.lastIndexOf(" ",i);
  if(space>0)i=space;
  return [value.slice(0,i).trimEnd(),value.slice(i).trimStart()];
}
export function contentsPages(snapshot,afterCover){
  const config=contentsOptions(snapshot.contentsLayout);
  const rows=snapshot.contents.map(row=>row.number+".  "+row.title+(row.reserve?" (frei)":""));
  const pages=[];
  let i=0,remainder="";
  do{
    const index=pages.length, key="contents:"+index, placement=snapshot.placements?.[key];
    const pageProfile=placement?.profile?printProfile(placement.profile):snapshot.profile;
    const requested=placement?.profile?.paper||placement?.paper||(placement?.a4?"a4":null);
    const explicit=paperSize(requested,placement?.profile||placement);
    let [width,height]=explicit||paperSize(config.paper)||contentsPaper(snapshot);
    if(!explicit&&((config.orientation==="landscape"&&width<height)||(config.orientation==="portrait"&&width>height))){
      [width,height]=[height,width];
    }
    const margins=slotMargins(pageProfile,afterCover+index+1,clamp(Number(snapshot.margin)||0,0,40));
    const contentWidth=width-margins.left-margins.right, contentHeight=height-margins.top-margins.bottom;
    const columns=Number(config.columns)|| (width>height&&contentWidth>=mmToPt(135)?2:1);
    const font=config.fontSize||(snapshot.projectType==="Marschbuch"?13:12), headingSize=font+5;
    const gutter=columns===2?font*1.35:0, colWidth=(contentWidth-gutter)/columns;
    const leading=font*1.35, capacity=Math.floor((contentHeight-headingSize-font*.35)/leading);
    if(capacity<1||colWidth<font*4)return [{width,height,ops:"",outputPaper:[width,height],contentsInvalid:true,key}];
    const lines=[];
    while(lines.length<capacity*columns&&(i<rows.length||remainder)){
      const [line,rest]=takeContentsLine(remainder||rows[i],colWidth/font);
      lines.push(line);remainder=rest;if(!remainder)i++;
    }
    const split=Math.ceil(lines.length/columns)||1;
    const title="Inhaltsverzeichnis";
    const titleSize=Math.min(headingSize,contentWidth/contentsTextWidth(title));
    const ops=text(title,0,contentHeight-headingSize,titleSize,"F2")+
      lines.map((line,i)=>text(line,Math.floor(i/split)*(colWidth+gutter),contentHeight-headingSize-leading*(1+i%split),font)).join("");
    const inner={width:contentWidth,height:contentHeight,ops,placement};
    const outputPaper=[width,height];
    const layout={inner,outputPaper,margins,key,columns};
    const geometry=placementGeometry(inner,{x:0,y:0,width,height},margins);
    pages.push({...layout,width,height,ops:geometry.ops||"",placement});
  }while(i<rows.length||remainder);
  return pages;
}
export function printPlan(groups, preset, margin = 14, settings=null) {
  const pages=[];
  const profile=settings?printProfile(settings):null;
  const numbers=new Map();
  let nextNumber=1;
  for(const group of groups)for(const p of group.pages)numbers.set(p,p.logicalNumber??nextNumber++);
  function sheet(group, pack, width, height, label, cols = 1) {
    const rows=Math.ceil(pack.length/cols),w=width/cols,h=height/rows;
    const items=pack.map((p,i)=>{
      const slot={x:(i%cols)*w,y:height-(Math.floor(i/cols)+1)*h,width:w,height:h};
      const number=numbers.get(p);
      const pageProfile=p.placement?.profile?printProfile(p.placement.profile):profile;
      const geometry=placementGeometry(p.inner||p,slot,p.margins||slotMargins(pageProfile,number,margin));
      const modern=Boolean(profile||p.placement?.precise||p.outputPaper);
      return {...geometry,logical:p.logical,number,invalid:Boolean(p.contentsInvalid||modern&&geometry.invalid),
        ops:modern?(geometry.ops||""):place(p,slot.x,slot.y,w,h,margin)};
    });
    pages.push({width,height,label,title:group.title,inputs:pack.length,logical:pack.map(p=>p.logical).filter(Boolean),items,
      invalid:items.some(item=>item.invalid),ops:items.map(item=>item.ops).join("")});
  }
  const override=p=>{
    const paper=p.placement?.profile?.paper||p.placement?.paper;
    return paper&&paper!=="layout"?paper:p.placement?.a4?"a4":null;
  };
  for (const group of groups) {
    const content = group.pages;
    if(content.length>1&&content.every(p=>p.width===420&&p.height===595&&!override(p)&&!paperSize(profile?.paper))&&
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
      if(p.outputPaper){sheet(group,[p],...p.outputPaper,p.columns===2?"Zweispaltiges Layout":"Einspaltiges Layout");i++;continue;}
      const type=override(p);
      const legacyA4=type==="a4"&&p.placement?.a4&&!p.placement?.paper;
      const custom=legacyA4?[595,842]:type?paperSize(type,p.placement.profile||p.placement):paperSize(profile?.paper,profile);
      if(custom){
        const label=type==="a4"?"A4 · Einzelblatt (angepasst)":
          type?paperKinds.find(([key])=>key===type)?.[1]||"Einzelblatt":paperKinds.find(([key])=>key===profile.paper)?.[1]||"Papierformat";
        sheet(group,[p],...custom,label);i++;continue;
      }
      if (group.score) {
        const target=preset==="Partitur · A4 skaliert" ? [595,842] : preset==="Partitur · Sonderformat 240 × 320" ? [680,907] : [p.width,p.height];
        const scaled=target[0]!==p.width||target[1]!==p.height;
        if(!scaled&&!p.placement&&!profile){
          const slot={x:0,y:0,width:p.width,height:p.height};
          pages.push({...p,label:"Partitur · Originalformat",title:group.title,inputs:1,logical:[p.logical].filter(Boolean),
            items:[{slot,area:slot,box:slot,freeX:0,freeY:0,anchorX:50,anchorY:50,number:numbers.get(p),logical:p.logical}]});
        }
        else sheet(group,[p],...target,scaled?"Partitur · proportional skaliert":"Partitur · Position angepasst");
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
      const incompatible=pack.findIndex(q=>q.width!==p.width||q.height!==p.height||override(q));
      if(incompatible>=0)pack.splice(incompatible);
      if (a5 && size > 1) {
        sheet(group, pack, size === 4 ? 1191 : 842, size === 4 ? 842 : 595, preset, 2); i += pack.length; continue;
      }
      const next = content[i + 1];
      if (!group.auxiliary && a4 && next?.width === 595 && next.height === 842 && !override(next) && preset === "Gemischt") {
        sheet(group, [p, next], 1191, 842, "A3 · 2 × A4", 2); i += 2; continue;
      }
      sheet(group, [p], p.width, p.height, a4 ? "A4 · Einzelblatt" : a5 ? "A5 · Einzelblatt" : "Originalformat");
      i++;
    }
  }
  return pages;
}
