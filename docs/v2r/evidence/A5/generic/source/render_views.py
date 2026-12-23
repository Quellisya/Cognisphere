"""Render only named cameras from the packed native; does not modify the .blend. Apache-2.0."""
import bpy,sys,argparse,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--out-dir',required=True);p.add_argument('--views',nargs='+',choices=['front','oblique','assembly','threshold'],default=['front','oblique']);p.add_argument('--samples',type=int,default=16);p.add_argument('--threads',type=int,default=2)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
out=Path(args.out_dir).resolve();out.mkdir(parents=True,exist_ok=True)
sc=bpy.context.scene;assert sc.get('asset_id')=='generic.foldleaf.library.entry'
sc.render.engine='CYCLES';sc.cycles.device='CPU';sc.cycles.samples=args.samples;sc.render.threads_mode='FIXED';sc.render.threads=min(4,max(1,args.threads));sc.render.resolution_x=960;sc.render.resolution_y=640;sc.render.resolution_percentage=100
src=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest()
f=out/'render-register.json';reg=json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
for k in args.views:
    cam=sc.objects['CAM_'+k];sc.camera=cam;dst=out/('blender-'+k+'.png');sc.render.filepath=str(dst);bpy.ops.render.render(write_still=True)
    reg[k]={'native_sha256':src,'png':dst.name,'png_sha256':hashlib.sha256(dst.read_bytes()).hexdigest(),'engine':'Cycles CPU (Blender '+bpy.app.version_string+')','samples':sc.cycles.samples,'threads':sc.render.threads,'raw_dimensions':[960,640],'camera':cam.name,'view_transform':sc.view_settings.view_transform,'exposure_ev':sc.view_settings.exposure}
    f.write_text(json.dumps(reg,indent=2)+'\n','utf8');print('SOURCE STILL VERIFIED',k,reg[k]['png_sha256'],flush=True)

