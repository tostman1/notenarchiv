export const scoreTypes=["Vollpartitur","Kurzpartitur","Direktionsstimme","Studienpartitur","Klavierauszug"];
export const scoreFixtures={
  scoreFull:{title:"Alpenfanfare",label:"A3 · Vollpartitur",pages:5,format:"A3",seed:15,score:12},
  scoreAlt:{title:"Alpenfanfare",label:"A3 · Alternativausgabe",pages:5,format:"A3",seed:16,score:12},
  scoreShort:{title:"Alpenfanfare",label:"A4 · Kurzpartitur",pages:3,format:"A4",seed:17,score:4},
  scoreDirection:{title:"Der letzte Walzer",label:"A4 · Direktionsstimme",pages:2,format:"A4",seed:18,score:2},
  scoreStudy:{title:"Abend am See",label:"240 × 320 mm · Studienpartitur",pages:4,format:"CustomScore",seed:19,score:8},
  scoreReduction:{title:"Alpenfanfare",label:"A4 · Klavierauszug",pages:2,format:"A4",seed:20,score:2},
  scoreMixed:{title:"Partitur und Stimme",label:"A3 · gemischte Quelle",pages:2,format:"A3",seed:21,scoreMixed:true},
  scoreReview:{title:"Bergwaerts",label:"A4 · mehrsystemiger Scan",pages:2,format:"A4",seed:22,score:8},
};
export const scoreCases=[
  ["M","Partituren im Archiv vergleichen","Voll- und Kurzpartitur ansehen, zwischen Sätzen springen und die bevorzugte Ausgabe wählen."],
  ["N","Eine Partitur im Eingang erkennen","Instrumentennamen als Beleg lesen und die Dokumentrolle korrigieren."],
  ["O","Partitur und Einzelstimme im Sammelscan","Logische Regionen mit verschiedenen Dokumentrollen bearbeiten."],
  ["P","Dirigiermappe und physischer Nachdruck","Besetzung prüfen, Originalformate und Skalierung vergleichen und einen historischen Duplexbogen abrufen."],
];
const edition=(id,label,type,pdf,revision=1)=>({id,label,type,pdf,revision,confirmed:true});
export function seedScores({works,queue,projects}) {
  works[1].scores=[
    edition("score-a","Dirigierausgabe · Satzfolge vollständig","Vollpartitur","scoreFull",2),
    edition("score-b","Alternative Ausgabe · überarbeitete Gravur","Vollpartitur","scoreAlt",1),
    edition("score-c","Kurzfassung · Gruppenstimmen","Kurzpartitur","scoreShort"),
    edition("score-d","Klavierauszug · Probenfassung","Klavierauszug","scoreReduction"),
  ];
  works[1].scorePreference="score-a";
  works[0].scores=[edition("score-e","Studienausgabe · Sonderformat","Studienpartitur","scoreStudy")];
  works[5].scores=[edition("score-f","Direktionsstimme · historische Form","Direktionsstimme","scoreDirection")];
  const project={id:"conductor",title:"Konzertmappe · Dirigat",type:"Konzertmappe",revision:1,overrides:{},scoreOverrides:{},archived:false,
    positions:[{id:"dir-1",work:"w1"},{id:"dir-2",work:"w0"},{id:"dir-3",work:"w5"},{id:"dir-4",work:"w3"}],
    conductor:{id:"m0",name:"Marlene Mayer",types:scoreTypes.slice()},participants:projects[0].participants.slice(0,3)};
  projects.push(project);
  queue.push({id:"q9",name:"Bergwaerts_Posaune_SCAN.pdf",pdf:"scoreReview",work:"w3",voice:27,role:"Unklar",scoreType:"",
    status:"Konflikt", evidence:"Dateiname: Posaune 1. Kopfzeile: Partitur. Mehrere gleichzeitig notierte Systeme mit Flöte, Klarinette und Posaune."},
    {id:"q10",name:"Alpenfanfare_Partitur_und_Stimme.pdf",pdf:"scoreMixed",work:"w1",voice:0,role:"Unklar",
      status:"Unklar", evidence:"Linke Hälfte: Partitursystem mit Instrumentennamen. Rechte Hälfte: getrennte Flötenstimme. Musikalische Rollen je Region prüfen."});
}
export function resolveScore(project,slot,works){
  const work=works.find(w=>w.id===slot.work);
  if(!work)return {state:"Reserve",source:"Gemeinsame Stückliste"};
  if(work.noScore)return {work,state:"Nicht vorgesehen",source:"Keine Partitur vorgesehen · Werkentscheidung"};
  const editions=(work.scores||[]).filter(x=>x.confirmed);
  const allowed=project.conductor?.types||scoreTypes;
  const manual=project.scoreOverrides?.[slot.id];
  if(manual){
    const edition=editions.find(e=>e.id===manual);
    return edition && allowed.includes(edition.type) ? {work,edition,state:"Bereit",source:"Explizite Positionswahl"} :
      {work,state:"Unvereinbar",source:"Gespeicherte Wahl passt nicht zur aktuellen Position oder zur Dirigieranforderung."};
  }
  const compatible=editions.filter(e=>allowed.includes(e.type));
  const preferred=compatible.find(e=>e.id===work.scorePreference);
  const edition=preferred|| (compatible.length===1 ? compatible[0] : null);
  return {work,edition,state:edition?"Bereit":compatible.length?"Unklar":"Fehlt",source:preferred?"Archivpräferenz":edition?"Einzige kompatible Ausgabe":"Auswahl erforderlich"};
}
export const realCorpus=[
  {
    id:"loyalLegion",file:"loyal-legion-full.pdf",type:"Vollpartitur",title:"The Loyal Legion",composer:"John Philip Sousa (1854–1932)",
    edition:"United States Marine Band, 2016, The Complete Marches of John Philip Sousa No. 41",
    sourceUrl:"https://s9.imslp.org/files/imglnks/usimg/5/56/IMSLP481201-PMLP779938-41_LoyalLegion.pdf",
    evidenceUrl:"https://www.marineband.marines.mil/Portals/175/Docs/Audio/Complete%20Marches%20of%20JPS/Sousa%20Marches_Public%20Domain%20letter.pdf?ver=2019-08-27-092217-827",
    licenseBasis:"Sousa died in 1932, outside the Austrian general life-plus-70 term. This particular edition declares itself in the public domain and the publisher authorizes copying.",
    sha256:"ebbd7557a6d81bf17aa09ac169afad0ca286e96e7a76a3618ce0fe2559b10dea",
    retrievalDate:"2026-12-07",status:"external unmodified original",transformations:[],scenarios:["M"],
  },
  {
    id:"elCapitan",file:"el-capitan-condensed.pdf",type:"Kurzpartitur",title:"El Capitan",composer:"John Philip Sousa (1854–1932)",
    edition:"The John Church Co., Cincinnati, 1896, plate 34006-11, BandMusic PDF Library scan",
    sourceUrl:"https://bmpdf.nyc3.cdn.digitaloceanspaces.com/pdf/E/ElCapitan-sc.pdf",evidenceUrl:"https://bandmusicpdf.org/elcapitan/",
    licenseBasis:"Historical John Church edition identified as public domain. The composer died in 1932 and the scan reproduces the published 1896 edition. Austrian base term checked against UrhG §60.",
    sha256:"ed72118697162a3a1ae4e5db1f14b4b015f2ce5db5644c8139fe06c45649402e",
    retrievalDate:"2026-12-07",status:"external unmodified original",transformations:[],scenarios:["M"],
  },
];
