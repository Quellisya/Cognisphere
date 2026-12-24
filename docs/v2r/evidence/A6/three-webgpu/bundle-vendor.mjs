/* Bundle exactly the verified local Three 0.187.0 release. No fetch or install. */
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const dir=path.dirname(fileURLToPath(import.meta.url)), nm=path.resolve(process.argv[2]||path.join(dir,'../../../../../frontend/node_modules'));
const th=path.join(nm,'three'), rb=path.join(nm,'rolldown');
for(const [p,v] of [[th,'0.187.0'],[rb,'1.5.1']]){
 if(JSON.parse(readFileSync(path.join(p,'package.json'),'utf8')).version!==v) throw Error('Unexpected package version: '+p);
}
const {rolldown}=await import(pathToFileURL(path.join(rb,'dist/index.mjs')).href);
const facade="export * from 'three/webgpu'; export {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';";
const vendor=path.join(dir,'vendor');mkdirSync(vendor,{recursive:true});
const build=await rolldown({input:'gpu-locked',platform:'browser',plugins:[{name:'local-vendor',resolveId(id){
 if(id==='gpu-locked')return '\0gpu-locked'; if(id==='three/webgpu'||id==='three')return path.join(th,'build','three.webgpu.js');
 if(id==='three/tsl')return path.join(th,'build','three.tsl.js');
 if(id.startsWith('three/addons/'))return path.join(th,'examples/jsm',id.slice(13));
},load(id){if(id==='\0gpu-locked') return facade;}}]});
const file=path.join(vendor,'three-webgpu.r187.mjs');
await build.write({file,format:'es',minify:true,comments:{legal:true},banner:'/*! Three.js r187, MIT; see THREE-LICENSE.txt. Offline native WebGPU and GLTFLoader, reproducibly bundled from the frontend lock. */'});
await build.close();
writeFileSync(path.join(vendor,'THREE-LICENSE.txt'),readFileSync(path.join(th,'LICENSE')));
const bytes=readFileSync(file);console.log(JSON.stringify({bytes:bytes.byteLength,sha256:createHash('sha256').update(bytes).digest('hex')}));
