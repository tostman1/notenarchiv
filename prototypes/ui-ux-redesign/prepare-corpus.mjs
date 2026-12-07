import {createHash} from "node:crypto";
import {mkdir,readFile,writeFile} from "node:fs/promises";
import {realCorpus} from "./score-data.mjs";
const dir=new URL("local-corpus/",import.meta.url);
await mkdir(dir,{recursive:true});
for(const f of realCorpus){
  const destination=new URL(f.file,dir);
  const old=await readFile(destination).catch(error=>{if(error.code!=="ENOENT")throw error;});
  const hash=bytes=>createHash("sha256").update(bytes).digest("hex");
  if(old && hash(old)===f.sha256){console.log("Verified "+f.file);continue;}
  if(old)throw new Error("Local file differs from its manifest. Verify or move it before retrying: "+f.file);
  const response=await fetch(f.sourceUrl,{signal:AbortSignal.timeout(20000)});
  if(!response.ok)throw new Error("Cannot retrieve "+f.file+": HTTP "+response.status);
  const bytes=new Uint8Array(await response.arrayBuffer());
  if(hash(bytes)!==f.sha256)throw new Error("Remote PDF differs from the verified original: "+f.file);
  await writeFile(destination,bytes,{flag:"wx"});
  console.log("Retrieved and verified "+f.file);
}
