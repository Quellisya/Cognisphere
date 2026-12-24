/* Extend A6's pinned, offline Three r187 WebGL2 facade with animation/orbit exports. */
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
const dir=path.dirname(fileURLToPath(import.meta.url));
if(!process.argv[2])throw Error('Pass an existing frontend node_modules directory (no download).');
const nm=path.resolve(process.argv[2]);
for(const [k,v] of [['three','0.187.0'],['rolldown','1.5.1']]){
 if(JSON.parse(readFileSync(path.join(nm,k,'package.json'),'utf8')).version!==v)throw Error('Use checked lock: '+k+' '+v);
}
const {rolldown}=await import(pathToFileURL(path.join(nm,'rolldown/dist/index.mjs')).href);
const facade="export {REVISION,WebGLRenderer,Scene,PerspectiveCamera,Color,Vector2,Vector3,Quaternion,Box3,Group,CubeTextureLoader,SRGBColorSpace,ACESFilmicToneMapping,PCFShadowMap,DirectionalLight,HemisphereLight,Raycaster,AnimationMixer,LoopRepeat,LoopOnce,Spherical,MathUtils,Mesh,InstancedMesh,Matrix4,Object3D,BoxGeometry,CylinderGeometry,ConeGeometry,IcosahedronGeometry,PlaneGeometry,SphereGeometry,TorusGeometry,RingGeometry,BufferGeometry,BufferAttribute,Float32BufferAttribute,Uint16BufferAttribute,Uint32BufferAttribute,MeshBasicMaterial,MeshStandardMaterial,MeshPhysicalMaterial,Line,LineSegments,LineBasicMaterial,Points,PointsMaterial,BackSide,DoubleSide,FrontSide,Fog,FogExp2,AmbientLight,PointLight,DataTexture,CanvasTexture,RGBAFormat,RepeatWrapping,ClampToEdgeWrapping,LinearFilter,LinearMipmapLinearFilter,Vector4,Euler,TextureLoader,SplineCurve,CatmullRomCurve3,DirectionalLightHelper,AdditiveBlending,NormalBlending,DynamicDrawUsage,NoColorSpace,ShaderMaterial,Sphere,Frustum} from 'three';export {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';";
const b=await rolldown({input:'a8-local-webgl',platform:'browser',plugins:[{name:'a8-local',resolveId(id){if(id==='a8-local-webgl')return '\0a8-local-webgl';if(id==='three')return path.join(nm,'three/build/three.module.js');if(id.startsWith('three/addons/'))return path.join(nm,'three/examples/jsm',id.slice(13));},load(id){if(id==='\0a8-local-webgl')return facade;}}]});
const out=path.join(dir,'vendor');mkdirSync(out,{recursive:true});
await b.write({file:path.join(out,'three.r187.js'),format:'es',minify:true,comments:{legal:true},banner:'/*! Three.js r187 + official GLTFLoader · MIT · see THREE-LICENSE.txt */'});await b.close();
writeFileSync(path.join(out,'THREE-LICENSE.txt'),readFileSync(path.join(nm,'three/LICENSE')));
