/* Rebuild the offline facade from an existing, exact upstream npm lock. No download or package install. */
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import path from 'node:path';import {fileURLToPath,pathToFileURL} from 'node:url';
const dest=path.dirname(fileURLToPath(import.meta.url)),nm=path.resolve(process.argv[2]||path.join(dest,'../../../../../frontend/node_modules'));
const version=n=>JSON.parse(readFileSync(path.join(nm,n,'package.json'),'utf8')).version;
if(version('three')!=='0.187.0'||version('rolldown')!=='1.5.1')throw Error('Use the repository-locked three@0.187.0, rolldown@1.5.1.');
const {rolldown}=await import(pathToFileURL(path.join(nm,'rolldown/dist/index.mjs')).href);
const exports='REVISION,WebGLRenderer,Scene,PerspectiveCamera,Color,Vector2,Vector3,Quaternion,Box3,Sphere,Matrix4,Object3D,Group,CubeTexture,SRGBColorSpace,LinearSRGBColorSpace,NoToneMapping,AgXToneMapping,ACESFilmicToneMapping,DirectionalLight,HemisphereLight,PointLight,Fog,PCFShadowMap,Mesh,MeshStandardMaterial,MeshBasicMaterial,OctahedronGeometry,InstancedMesh,BufferGeometry,BufferAttribute,DynamicDrawUsage,LineSegments,LineBasicMaterial,Raycaster,NearestFilter,LinearFilter,ClampToEdgeWrapping';
const code='export {'+exports+'} from "three"; export {GLTFLoader} from "three/addons/loaders/GLTFLoader.js";';
const bundle=await rolldown({input:'a6-webgl-local',platform:'browser',plugins:[{name:'local-locked',resolveId(id){if(id==='a6-webgl-local')return '\0a6-webgl-local';if(id==='three')return path.join(nm,'three/build/three.module.js');if(id.startsWith('three/addons/'))return path.join(nm,'three/examples/jsm',id.slice(13));},load(id){if(id==='\0a6-webgl-local')return code;}}]});
const d=path.join(dest,'vendor');mkdirSync(d,{recursive:true});await bundle.write({file:path.join(d,'three.r187.js'),format:'es',minify:true,comments:{legal:true},banner:'/*! Three.js r187 + GLTFLoader · MIT · see THREE-LICENSE.txt */'});await bundle.close();
writeFileSync(path.join(d,'THREE-LICENSE.txt'),readFileSync(path.join(nm,'three/LICENSE')));
