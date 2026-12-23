"""Blender 5.3.x glue for cognisphere.surface-kit. No network and no external add-on scripts.
Example: import blender_materials as csk; obj.data.materials.append(csk.make('M06'))
Project-original; see repository LICENSE. Caller supplies physical UV0; see README.
"""
from pathlib import Path
import bpy,json,hashlib
ROOT=Path(__file__).resolve().parent
def _native_color(h):
 s=[int(h[i:i+2],16)/255. for i in (1,3,5)]
 return tuple(t/12.92 if t<.04045 else ((t+.055)/1.055)**2.4 for t in s)+(1.,)
def map_image(path,encoding,pack=True):
 p=Path(path);key='CSK_0_1_'+p.stem
 im=bpy.data.images.get(key)
 if im is None:
  im=bpy.data.images.load(str(p.resolve()),check_existing=False);im.name=key
  im.colorspace_settings.name='sRGB' if encoding=='sRGB' else 'Non-Color'
  im['kit_map_sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
  if pack:im.pack();im.filepath='//'+p.relative_to(ROOT).as_posix()
 return im
def make(id,*,name=None,contact=False,exposure=0.,emissive=False,transmissive=False,pack=True,root=ROOT):
 """exposure=1 wet/exposed; no input means dry. contact applies ONLY to named M06 patches.
 Opaque dielectric outside options, optional transmission/emission does not encode user state."""
 if contact and id!='M06':raise ValueError('Contact coupon is calibrated only for M06')
 root=Path(root).resolve();db=json.loads((root/'family.json').read_text(encoding='utf8'));rec=db['materials'][id];variant=db['variants']['M06_contact'] if contact else rec
 matname=name or ('CSK_'+id+('_contact' if contact else '')+('_exposed' if exposure else '')+('_glass' if transmissive else '')+('_marker' if emissive else ''))
 mat=bpy.data.materials.get(matname)
 if mat:return mat
 mat=bpy.data.materials.new(matname);mat.use_nodes=True;mat.diffuse_color=_native_color(rec['nominal_srgb_hex'])
 mat['surface-kit']='cognisphere.surface-kit@0.1.0';mat['surface-id']=id;mat['uv-meters-per-repeat']=1.;mat['image-variant']='contact' if contact else 'base';mat['surface_role']=rec['role']
 nt=mat.node_tree;N=nt.nodes;L=nt.links;bs=N['Principled BSDF'];bs.location=(490,100);N['Material Output'].location=(790,120)
 uv=N.new('ShaderNodeTexCoord');uv.location=(-850,90)
 tex={}
 for j,key in enumerate(('basecolor','normal','orm')):
  node=N.new('ShaderNodeTexImage');node.label=id+' / '+key;node.name='CSK '+key;node.location=(-560,320-j*330)
  node.image=map_image(root/variant['maps'][key]['file'],'sRGB' if key=='basecolor' else 'linear',pack);node.extension='EXTEND' if contact else 'REPEAT';node.interpolation='Linear';L.new(uv.outputs['UV'],node.inputs['Vector']);tex[key]=node
 L.new(tex['basecolor'].outputs['Color'],bs.inputs['Base Color'])
 n=N.new('ShaderNodeNormalMap');n.space='TANGENT';n.location=(72,-80);n.inputs['Strength'].default_value=1.;L.new(tex['normal'].outputs['Color'],n.inputs['Color']);L.new(n.outputs['Normal'],bs.inputs['Normal'])
 sep=N.new('ShaderNodeSeparateColor');sep.mode='RGB';sep.location=(-155,-330);L.new(tex['orm'].outputs['Color'],sep.inputs['Color']);L.new(sep.outputs['Blue'],bs.inputs['Metallic'])
 if exposure:
  f=N.new('ShaderNodeMath');f.operation='MULTIPLY';f.name='Exposed wetness x roughness';f.location=(97,-280);f.inputs[1].default_value=1.-.48*min(1,max(0,float(exposure)));L.new(sep.outputs['Green'],f.inputs[0]);L.new(f.outputs[0],bs.inputs['Roughness'])
 else:L.new(sep.outputs['Green'],bs.inputs['Roughness'])
 # This reserved socket is recognized by Blender's glTF 2.0 exporter. Do NOT multiply AO into base color.
 tag=bpy.data.node_groups.get('glTF Material Output')
 if not tag:
  tag=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree');tag.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
 gs=N.new('ShaderNodeGroup');gs.node_tree=tag;gs.location=(75,-505);L.new(sep.outputs['Red'],gs.inputs['Occlusion'])
 bs.inputs['IOR'].default_value=rec['nominal_ior']
 if transmissive and id=='M08':bs.inputs['Transmission Weight'].default_value=rec['optional_transmission']
 if emissive and id=='M10':
  bs.inputs['Emission Color'].default_value=_native_color(rec['nominal_srgb_hex']);bs.inputs['Emission Strength'].default_value=rec['optional_emissive_strength']
 return mat
