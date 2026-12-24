/* npm dependencies are used only at build time. Served application makes no npm or CDN requests. */
import fs from 'node:fs';import path from 'node:path';import {createHash} from 'node:crypto';import {fileURLToPath,pathToFileURL} from 'node:url';import {createRequire} from 'node:module';
const here=path.dirname(fileURLToPath(import.meta.url)), nm=path.resolve(process.argv[2]||path.join(here,'node_modules')), req=createRequire(path.join(nm,'../a6-resolve.cjs')), out=path.join(here,'vendor');
fs.mkdirSync(out,{recursive:true});
const versions={'@babylonjs/core':'9.40.0','@babylonjs/loaders':'9.40.0','esbuild':'0.28.2'};
const lock=JSON.parse(fs.readFileSync(path.join(nm,'..','package-lock.json'),'utf8'));
const selected={};
for(const [name,v] of Object.entries(versions)){
 const pkg=JSON.parse(fs.readFileSync(path.join(nm,name,'package.json'),'utf8'));
 const l=lock.packages['node_modules/'+name];if(pkg.version!==v||l?.version!==v||!l?.integrity?.startsWith('sha512-')||!l?.resolved.startsWith('https://registry.npmjs.org/'))throw Error('Dependency did not match official pin '+name);
 selected[name]={version:v,license:pkg.license,url:l.resolved,integrity:l.integrity};
 if(name.startsWith('@babylonjs')){
 let license=fs.readdirSync(path.join(nm,name)).find(f=>/^license(\.md|\.txt)?$/i.test(f));if(!license)throw Error('License missing '+name);
 fs.copyFileSync(path.join(nm,name,license),path.join(out,name.split('/')[1]+'-LICENSE.txt'));
 for(const f of fs.readdirSync(path.join(nm,name)).filter(f=>/^notice(\.md|\.txt)?$/i.test(f)))fs.copyFileSync(path.join(nm,name,f),path.join(out,name.split('/')[1]+'-NOTICE.txt'));
 }
}
const esm=req('esbuild'), result=await esm.build({absWorkingDir:path.dirname(nm),stdin:{contents:fs.readFileSync(path.join(here,'facade.mjs'),'utf8'),sourcefile:'cognisphere-a6-babylon-facade.mjs',resolveDir:path.dirname(nm),loader:'js'},bundle:true,write:false,metafile:true,format:'esm',platform:'browser',target:'es2022',charset:'utf8',legalComments:'eof',minify:true,logLevel:'warning',banner:{js:'/*! Babylon.js 9.40.0, Babylon.js authors, Apache-2.0. Runtime core + official glTF 2 loader. See adjacent licenses. */'}});
if(result.outputFiles.length!==1)throw Error('Offline requires one locally served JS');
const js=result.outputFiles[0].contents, outputName='babylon.9.40.0.mjs';fs.writeFileSync(path.join(out,outputName),js);
const report={packages:selected,bundle:outputName,bytes:js.byteLength,sha256:createHash('sha256').update(js).digest('hex'),esModules:Object.keys(result.metafile.inputs).length,externalImports:Object.values(result.metafile.outputs).flatMap(x=>x.imports.filter(v=>v.external).map(v=>v.path)),note:'One runtime ES module; no npm install or network access at runtime. esbuild is not shipped to the client.'};
if(report.externalImports.length)throw Error('Cross-bundle dependency: '+report.externalImports.join(' '));
fs.writeFileSync(path.join(out,'provenance.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));
