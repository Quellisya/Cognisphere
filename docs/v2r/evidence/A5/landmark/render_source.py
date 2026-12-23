"""Render approved source views from delivered packed .blend, no regeneration or author-side dependencies."""
from pathlib import Path
import bpy,sys,argparse
sc=bpy.context.scene
av=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--views',default='v08-front,v08-oblique');p.add_argument('--cpu',action='store_true')
ar=p.parse_args(av)
if sc.get('source_version')!='landmark.ai.core.ring-bay@0.1.0':raise ValueError('Wrong scene')
ar.out.mkdir(parents=True,exist_ok=True)
hi=bpy.data.collections['A5_LANDMARK_HIGH'];rt=bpy.data.collections['A5_LANDMARK_RUNTIME'];hi.hide_viewport=False;hi.hide_render=False;rt.hide_viewport=True;rt.hide_render=True
sc.render.threads_mode='FIXED';sc.render.threads=2
if ar.cpu:sc.cycles.device='CPU';print('RENDER CPU: 2 threads',flush=True)
else:
 pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type='OPTIX'
 devs=pref.get_devices_for_type('OPTIX')
 if not any(d.type=='OPTIX' for d in devs):raise RuntimeError('No OptiX device; obtain a CPU slot and use --cpu explicitly.')
 for d in devs:d.use=(d.type=='OPTIX')
 sc.cycles.device='GPU';print('RENDER OPTIX: '+','.join(d.name for d in devs if d.use),flush=True)
for name in ar.views.split(','):
 if name not in ('v08-front','v08-oblique','ring-splice','core-port','assembly','service-context'):raise ValueError(name)
 sc.camera=bpy.data.objects['Source.'+name];sc.render.filepath=str((ar.out/('source-'+name+'.png')).resolve());print('BEGIN_VIEW',name,flush=True)
 bpy.ops.render.render(write_still=True)
 print('FINISHED_VIEW',name,flush=True)
