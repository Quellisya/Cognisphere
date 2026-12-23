"""A5 original finish bindings for the shared 1000mm material kit."""
import sys,bpy
from pathlib import Path
def lin(h):
 def to(v):v=int(v,16)/255;return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
 return tuple(to(h[i:i+2]) for i in (0,2,4))+(1,)
def plain(name,h,rough,m,emit=0,trans=0):
 mat=bpy.data.materials.new(name);mat.use_nodes=True;bs=mat.node_tree.nodes.get('Principled BSDF');a=lin(h);mat.diffuse_color=a;bs.inputs['Base Color'].default_value=a;bs.inputs['Metallic'].default_value=m;bs.inputs['Roughness'].default_value=rough
 if emit:bs.inputs['Emission Color'].default_value=a;bs.inputs['Emission Strength'].default_value=emit
 if trans:bs.inputs['Transmission Weight'].default_value=trans;bs.inputs['IOR'].default_value=1.46
 mat['authorship']='cognisphere V2R original calibrated uniform finish';return mat
def prepare(sourcedir):
 d=Path(sourcedir).resolve()
 if not (d/'blender_materials.py').exists():raise FileNotFoundError('Missing declared authored surface kit: '+str(d))
 sys.path.insert(0,str(d));import blender_materials as csk
 p={k:csk.make(k,emissive=k=='M10') for k in ('M03','M05','M06','M07','M08','M09','M10')}
 p['WEAR']=csk.make('M06',contact=True,name='LM_A5_SingleContactCoupon')
 p['STONE']=csk.make('M02');p['MINERAL']=p['STONE'];p['CONTACT']=p['M06']
 p['M04']=plain('LM_M04_BeadBlastedPearl','aebcb9',.34,.63)
 p['SEAL']=plain('LM_SplitLabyrinth_EPDM','243034',.61,.02)
 p['INLAY']=plain('LM_PaleEnamel_Inlay','d6dbcb',.33,.12)
 p['PAINT']=plain('LM_MutedInspectionWitness','b37e4a',.42,.03)
 p['LENS']=csk.make('M08',name='LM_M08_DiagnosticLens',transmissive=True)
 return p
