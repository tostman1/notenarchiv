import {createServer} from "node:http";
import {createHash} from "node:crypto";
import {readFile} from "node:fs/promises";
import {fileURLToPath} from "node:url";
import {fixtures} from "./data.mjs";
import {fixturePdf} from "./pdf.mjs";
import {realCorpus} from "./score-data.mjs";

const port = Number(process.env.NOTENARCHIV_PROTO_PORT || 4177);
const base = new URL("./", import.meta.url);
const vendor = new URL("../../static/vendor/pdfjs/", base);
const assets = new Set(["index.html", "styles.css", "app.mjs", "views.mjs", "projects.mjs", "ui.mjs", "viewer.mjs", "data.mjs", "pdf.mjs", "scores.mjs", "score-data.mjs"]);
const mime = {html: "text/html; charset=utf-8", css: "text/css; charset=utf-8", mjs: "text/javascript; charset=utf-8",
  pdf: "application/pdf", pfb: "application/octet-stream", ttf: "font/ttf", wasm: "application/wasm", json: "application/json"};
const files = Object.fromEntries(Object.keys(fixtures).map(key => [key, fixturePdf(key)]));
const manifest = Object.entries(fixtures).map(([id, f]) => ({
  id, sourceUrl: null, title: f.title, composer: "Original generative demo material", edition: f.label,
  licenseBasis: "No third-party score or historical scan incorporated", retrievalDate: null,
  sha256: createHash("sha256").update(files[id]).digest("hex"),
  status: ["faint", "crop", "combined", "corrupt"].includes(id) ? "synthetic scenario variant" : "synthetic original",
  transformations: f.broken ? ["intentionally invalid PDF bytes"] : f.scan ? ["synthetic skew", "paper tint", "edge shading"] :
    f.combined ? ["two notated systems on a native-size scanner sheet"] : [],
  scenarios: f.booklet ? ["J"] : f.combined ? ["B"] : f.broken ? ["L"] : f.scan ? ["A", "C", "F", "L"] : ["D", "E", "G", "I"],
}));
for(const entry of realCorpus){
  try {
    const bytes=await readFile(new URL("local-corpus/"+entry.file,base));
    if(createHash("sha256").update(bytes).digest("hex")!==entry.sha256){
      console.warn("Unexpected local PDF checksum: "+entry.file);continue;
    }
    files[entry.id]=bytes;manifest.push(entry);
  } catch(error){if(error.code!=="ENOENT")console.warn(error.message);}
}
const server = createServer(async (req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const path = url.pathname.slice(1) || "index.html";
  const pdf = /^media\/([A-Za-z0-9]+)\.pdf$/.exec(path);
  const vendorPath = /^vendor\/((?:build\/pdf(?:\.worker)?\.mjs)|(?:(?:standard_fonts|wasm)\/[\w.-]+))$/.exec(path);
  try {
    let payload;
    if (path === "corpus-manifest.json") payload = JSON.stringify(manifest, null, 2);
    else if (pdf && Object.hasOwn(files, pdf[1])) payload = files[pdf[1]];
    else if (assets.has(path)) payload = await readFile(new URL(path, base));
    else if (vendorPath) payload = await readFile(new URL(vendorPath[1], vendor));
    else { res.writeHead(404); res.end(); return; }
    res.writeHead(200, {
      "Content-Type": mime[path.split(".").at(-1)] || "application/octet-stream",
      "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
      "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; worker-src 'self' blob:; object-src 'none'; script-src 'self' 'wasm-unsafe-eval'",
      "Cache-Control": "no-store",
    });
    res.end(payload);
  } catch (error) {
    console.error(error.message);
    res.writeHead(500);
    res.end();
  }
});
server.on("error", error => { console.error(error.message); process.exitCode = 1; });
server.listen(port, "127.0.0.1", () => console.log(`Notenarchiv: http://127.0.0.1:${port}/  (Ctrl+C zum Beenden)\n${fileURLToPath(base)}`));
process.on("SIGINT", () => server.close());
