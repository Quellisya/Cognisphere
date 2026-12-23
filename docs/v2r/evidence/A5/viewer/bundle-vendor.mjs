/* Copy the locked library from a LOCAL project npm install. No npm or CDN access here. */
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const here=path.dirname(fileURLToPath(import.meta.url)), nm=path.resolve(process.argv[2]||path.join(here,'../../../../../frontend/node_modules'));
const pkg=JSON.parse(readFileSync(path.join(nm,'three/package.json'),'utf8'));
if(pkg.version!=='0.187.0')throw Error('This evidence requires the repository lock: three@0.187.0.');
const rb=JSON.parse(readFileSync(path.join(nm,'rolldown/package.json'),'utf8'));
if(rb.version!=='1.5.1')throw Error('Use locked rolldown@1.5.1.');
const {rolldown}=await import(pathToFileURL(path.join(nm,'rolldown/dist/index.mjs')).href);
const dir=path.join(here,'vendor');mkdirSync(dir,{recursive:true});
const facade='export {REVISION,WebGLRenderer,Scene,PerspectiveCamera,Color,Vector2,Vector3,Box3,Raycaster,DataTexture,FloatType,RGBAFormat,EquirectangularReflectionMapping,LinearSRGBColorSpace,SRGBColorSpace,AgXToneMapping,DirectionalLight,PCFShadowMap,PMREMGenerator} from "three"; export {GLTFLoader} from "three/addons/loaders/GLTFLoader.js"; export {OrbitControls} from "three/addons/controls/OrbitControls.js";';
const bundle=await rolldown({input:'a5-entry',platform:'browser',plugins:[{name:'local-locked-three',resolveId(id){if(id==='a5-entry')return '\0a5-entry';if(id==='three')return path.join(nm,'three/build/three.module.js');if(id.startsWith('three/addons/'))return path.join(nm,'three/examples/jsm',id.slice(13));},load(id){if(id==='\0a5-entry')return facade;}}]});
await bundle.write({file:path.join(dir,'three.r187.js'),format:'es',minify:true,comments:{legal:true},banner:'/*! three.js r187; three.js authors; MIT, see THREE-LICENSE.txt. Offline A5 subset. */'});await bundle.close();
writeFileSync(path.join(dir,'THREE-LICENSE.txt'),readFileSync(path.join(nm,'three/LICENSE')));
