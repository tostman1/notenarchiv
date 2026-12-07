import {scoreFixtures,scoreCases,seedScores} from "./score-data.mjs";
const names = [
  ["Abend am See", "Lena Waldner", "Konzertstück", "4:20", "a3"],
  ["Alpenfanfare", "Jonas Berger", "Fanfare", "2:35", "native"],
  ["Auf dem Dorfplatz", "Clara Auer", "Polka", "3:15", "a4"],
  ["Bergwärts", "Theo Kern", "Marsch", "2:48", "march"],
  ["Blaue Stunde", "Mira Feld", "Konzertstück", "5:10", "bass"],
  ["Der letzte Walzer", "Lena Waldner", "Walzer", "3:40", "a5"],
  ["Ein neuer Morgen", "Emil Reiter", "Marsch", "2:24", "a4"],
  ["Feldzeichen", "Jonas Berger", "Marsch", "2:10", "a3"],
  ["Fest am Fluss", "Clara Auer", "Polka", "3:05", "a4"],
  ["Gipfelwind", "Theo Kern", "Marsch", "2:58", "march"],
  ["Helle Wege", "Mira Feld", "Fanfare", "2:14", "native"],
  ["Im Lindenhof", "Emil Reiter", "Walzer", "3:32", "a5"],
];
export const families = ["Flöte", "Oboe", "Klarinette", "Altsaxofon", "Tenorsaxofon", "Trompete", "Flügelhorn", "Horn", "Tenorhorn", "Posaune", "Euphonium", "Tuba"];
export const voices = families.flatMap((name, i) => Array.from({length: 3}, (_, j) => ({
  id: i * 3 + j, name: name + " " + (j + 1), family: name,
  variant: i > 8 ? "C · Bassschlüssel" : i === 3 ? "Es · Violinschlüssel" : i === 0 || i === 1 ? "C · Violinschlüssel" : "B · Violinschlüssel",
})));
export const editions = voice => [voices[voice]?.variant, ...([8, 9, 10].includes(Math.floor(voice / 3)) ? ["B · Violinschlüssel"] : [])].filter(Boolean);
const first = ["Marlene", "Paul", "Nora", "Jakob", "Ida", "Felix", "Eva", "Lukas", "Alma", "Levi"];
const last = ["Mayer", "Auer", "Huber", "Kern", "Wolf", "Leitner"];
export const fixtures = {
  ...scoreFixtures,
  a4: {title: "Bergwaerts", label: "A4 · digital", pages: 3, format: "A4", seed: 3},
  a3: {title: "Abend am See", label: "A4 · digital", pages: 2, format: "A4", seed: 1},
  native: {title: "Alpenfanfare", label: "A3 · Original", pages: 1, format: "A3", seed: 2},
  a5: {title: "Der letzte Walzer", label: "A5 · Einzelblatt", pages: 1, format: "A5", seed: 5},
  march: {title: "Bergwaerts", label: "170 × 120 mm", pages: 1, format: "Marschbuch", seed: 4},
  bass: {title: "Blaue Stunde", label: "A4 · Bassschlüssel", pages: 2, format: "A4", seed: 6, bass: true},
  faint: {title: "Bergwaerts", label: "A4 · schiefer Scan", pages: 2, format: "A4", seed: 7, scan: true},
  combined: {title: "Stimmen auf einem Bogen", label: "A3 · zusammengesetzter Scan", pages: 2, format: "A3", seed: 8, combined: true},
  booklet: {title: "Kleine Maersche", label: "A5 · 125 Stücke", pages: 25, format: "A5", seed: 9, booklet: true},
  bookletBass: {title: "Kleine Maersche · Bass", label: "A5 · Bassstimme", pages: 26, format: "A5", seed: 10, booklet: true, bass: true},
  crop: {title: "Rand und Schatten", label: "A4 · Randabschattung", pages: 1, format: "A4", seed: 11, scan: true},
  corrupt: {title: "Beschädigte Datei", label: "A4 · beschädigt", pages: 1, broken: true},
};
export const scenarios = [
  ...scoreCases,
  ["A", "Eine neue Stimme prüfen", "Vorschlag korrigieren, Sichtprüfung festhalten und für das Demo-Archiv freigeben."],
  ["B", "Einen Sammelscan aufteilen", "Regionen auf dem Notenblatt bearbeiten und eine logische Folge ansehen."],
  ["C", "Mehrere Dokumente prüfen", "Mit der Tastatur durch den Eingang gehen und geprüfte Dateien gemeinsam bestätigen."],
  ["D", "Ein Marschbuch zusammenstellen", "Projekt, gemeinsame Stückliste, Reserveplätze und Stimmen bis zur Vorprüfung bearbeiten."],
  ["E", "Die richtige Notation wählen", "Für dieselbe musikalische Rolle passende Schlüssel und Transpositionen wählen."],
  ["F", "Eine fehlende Stimme ergänzen", "Von der Matrix in den Eingang wechseln, eine Stimme prüfen und zur Zuordnung zurückkehren."],
  ["G", "Ein verlorenes Blatt nachdrucken", "Einen gespeicherten Stand für eine Person und eine Position abrufen."],
  ["H", "Ein Stück an derselben Position ersetzen", "Das Stück austauschen und die gemeinsame Nummer beibehalten."],
  ["I", "Gemischte Papierformate drucken", "A3, A4 und A5 in der Bogenvorschau prüfen."],
  ["J", "In einem Spielheft zu Stück 87 springen", "Fundstellen je Stimme ansehen und das Originalheft erhalten."],
  ["K", "Mitten in der Prüfung den Modus wechseln", "Einen Entwurf beginnen und in einem anderen Modus weiterarbeiten."],
  ["L", "Einen Fehler im Eingang bearbeiten", "Beschädigte Dateien, fehlende Quellen, Dubletten und unterbrochene Verarbeitung untersuchen."],
];
export const id = () => crypto.randomUUID();
export function movementParent(work){
  if(work.parentWork)return work.parentWork;
  const seed=/^w(\d+)$/.exec(work.id);
  const index=Number(seed?.[1]);
  // Browser data from before the demo catalog included explicit parent identifiers.
  return index>12&&index<96?"w"+index%names.length:undefined;
}
export function demo() {
  const works = Array.from({length: 96}, (_, i) => {
    const [title, composer, genre, duration, pdf] = names[i % names.length];
    const actualTitle = i === 12 ? "Kleine Märsche" : i < 12 ? title : title + " · Satz " + (1 + Math.floor(i / 12));
    return {id: "w" + i, parentWork:i>12?"w"+(i%names.length):undefined, title: actualTitle, composer, arranger: i % 3 === 0 ? "Emil Reiter" : "", genre: i === 12 ? "Sammlung" : genre,
      duration, pdf: i === 12 ? "booklet" : pdf, tags: i % 3 === 0 ? "Festprogramm" : "Blasorchester",
      missing: i === 3 ? [27] : i % 7 === 0 && i > 0 ? [i % 36] : [], version: 1};
  });
  const members = Array.from({length: 58}, (_, i) => ({
    id: "m" + i, name: first[i % 10] + " " + last[Math.floor(i / 10)], voice: (i + 27) % 36, active: i < 54,
    ensemble: i < 36 ? "Großes Orchester" : i < 48 ? "Jugendkapelle" : "Kinderkapelle", notation: editions((i + 27) % 36)[0],
  }));
  function project(id, title, workIds, memberIds) {
    return {id, title, type: id === "large" ? "Konzertmappe" : "Marschbuch", revision: 1,
      positions: workIds.map((work, i) => ({id: id + "-s" + i, work})),
      participants: memberIds.map(m => {
        const member = members[m];
        return {id: member.id, name: member.name, voice: member.voice, notation: member.notation, role: String(m % 4 + 1)};
      }), overrides: {}, archived: false};
  }
  const projects = [
    project("summer", "Marschbuch · Sommer 2026", ["w3", "w1", null, "w5", "w2", "w6"], [0, 1, 2, 3, 4, 5]),
    project("large", "Konzertmappe · Jahreskonzert", works.map(w => w.id), members.slice(0, 54).map((_, i) => i)),
  ];
  const queue = [
    {id: "q1", name: "IMG_0421.pdf", pdf: "faint", work: "w3", voice: 28, truth: 27, status: "Konflikt", evidence: "Kopfzeile: Posaune 1 in C. Dateiname und Vorschlag stimmen nicht überein."},
    {id: "q2", name: "Stimmenbogen_0422.pdf", pdf: "combined", work: "w1", voice: 16, status: "Neue Datei", evidence: "Zwei Stimmen je Bogen. Linke und rechte Hälfte getrennt sichten."},
    {id: "q3", name: "Walzer_Floete.pdf", pdf: "a5", work: "w5", voice: 0, status: "Neue Datei", evidence: "Textschicht: Der letzte Walzer · Flöte 1."},
    {id: "q4", name: "IMG_0424.pdf", pdf: "faint", work: "w3", voice: 27, status: "Dublette", evidence: "Identischer Demo-Hash wie IMG_0421.pdf. Identität vor Zuordnung überprüfen."},
    {id: "q5", name: "IMG_0425.pdf", pdf: "corrupt", work: "w3", voice: 27, status: "Fehler", evidence: "PDF kann nicht gelesen werden. Intakte Quelle im RAW-Ordner bereitstellen."},
    {id: "q6", name: "Mappe_0426.pdf", pdf: null, work: "w0", voice: 0, status: "Quelle fehlt", evidence: "Quelldatei nicht erreichbar. Erneut bereitstellen und danach indizieren."},
    {id: "q7", name: "Stapel_Nord.pdf", pdf: "crop", work: "w7", voice: 3, status: "Unterbrochen", evidence: "Erkennung wurde unterbrochen. Der Wiederanlauf ist in der Demo nachvollziehbar."},
    {id: "q8", name: "Scan_ohne_Titel.pdf", pdf: "bass", work: "", voice: "", status: "Unklar", evidence: "Der Titel ist nicht eindeutig. Werk und Stimme manuell auswählen."},
  ];
  seedScores({works,queue,projects});
  return {version: 1, mode: "Standard", works, members, projects, queue, exports: [], derivatives: [], feedback: [],
    forms: {}, drafts: {}, tabs: {}, filter: {query: "", genre: "", sort: "", availability: "", duration: "", columns: false},
    archiveId: "w0", reviewId: "q1", projectId: "summer", archiveTab: "Stimmen", archiveVoice: 0,
    projectTab: "Stückliste", reviewFilter: "Offen", pages: {}, chosen: [], checked: [], matrixPage: 0, matrixCol: 0,
    matrixQuery: "", matrixMissing: false, layout: "Gemischt", selectedCase: "", queueReturn: null, sessions: [],
    printTemplates: [], settingsTab: "Benutzeroberfläche", showPdf: true};
}
export function inspection(s,q){
  const revision=q.pdf+":"+(q.reviewRevision||0);
  const saved=s.drafts[q.id]?.inspection;
  const pages=saved?.revision===revision?saved.pages:[];
  const total=fixtures[q.pdf]?.pages||0;
  return {revision,pages,total,complete:total>0&&Array.from({length:total},(_,i)=>i+1).every(n=>pages.includes(n))};
}
export function invalidateOutputAcknowledgement(s,id){
  for(const key of ["output:","alternate-output:"]){
    const setup=s.forms[key+id];
    if(setup)setup.ack=false;
  }
}
export function selectOutputKind(s,p,kind){
  const key="output:"+p.id, current=s.forms[key]||{};
  if(current.kind===kind)return current;
  const parkedKey="alternate-output:"+p.id;
  const wasScore=current.kind==="Dirigiermappe", score=kind==="Dirigiermappe";
  if(wasScore!==score){
    const parked=s.forms[parkedKey];
    s.forms[parkedKey]=current;
    s.forms[key]=parked||(score?{format:"Druck-PDF",layout:"Partitur · Originalformat",duplex:true}:{});
  }else current.ack=false;
  (s.forms[key]||=current).kind=kind;
  return s.forms[key];
}
export const publishedPart=(work,voice,notation)=>work.publishedParts?.[voice+":"+notation];
export const missingVoices=work=>work.missing.filter(voice=>!editions(voice).some(notation=>publishedPart(work,voice,notation)));
export function resolve(project, slot, participant, works) {
  const work = works.find(w => w.id === slot.work);
  if (!work) return {state: "Reserve", source: "Gemeinsame Stückliste"};
  const override = project.overrides[slot.id + ":" + participant.id];
  const voice = override?.voice ?? participant.voice;
  const notation = override?.notation ?? (override?.voice === undefined ? participant.notation : editions(voice)[0]);
  const source = override ? "Persönliche Positionswahl" : "Gespeicherte Projektstimme";
  if (!editions(voice).includes(notation)) return {state: "Unvereinbar", work, voice, notation, source};
  const published=publishedPart(work,voice,notation);
  if (!published&&work.missing.includes(voice)) return {state: "Fehlt", work, voice, notation, source};
  const exact = published||work.approved?.[voice];
  return {state: "Bereit", work, voice, notation, source, pdf: exact?.pdf ?? work.pdf,
    revision: exact?.revision ?? work.version};
}
export const defaultOrchestras=["Kinderkapelle","Jugendkapelle","Großes Orchester"];
export function orchestraNames(s){
  return [...new Set([...defaultOrchestras,...(s.orchestras||[]),...s.members.map(m=>m.ensemble).filter(Boolean)])];
}
export function availableParticipants(s,p){
  const normalize=value=>value.normalize("NFD").replace(/\p{Diacritic}/gu,"").toLocaleLowerCase("de");
  const needle=normalize(String(s.forms.memberQuery||""));
  const group=s.forms["memberGroup:"+p.id]||"";
  return s.members.filter(m=>m.active&&!p.participants.some(person=>person.id===m.id)&&
    (!group||m.ensemble===group)&&normalize(m.name+" "+voices[m.voice]?.name).includes(needle));
}
export const pdfSizes = {A4: [595, 842], A3: [1191, 842], A5: [420, 595], Marschbuch: [482, 340], CustomScore: [680, 907]};
