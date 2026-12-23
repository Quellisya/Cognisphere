"""Fingerprint only original high art, studio lighting, source cameras and packed materials; never export."""
import bpy,sys,json,argparse,struct,hashlib,array
from pathlib import Path
def hashb(q):return hashlib.sha256(q).hexdigest()
def canon(d):return json.dumps(d,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()
def scalar(x):
 if isinstance(x,(int,float,str,bool)) or x is None:return x
 try:return list(x)
 except TypeError:return getattr(x,'name',str(type(x)))
def floats(values):
 a=array.array('f',values)
 if sys.byteorder!='little':a.byteswap()
 return a.tobytes()
def matrix(o):return [[float(a) for a in row] for row in o.matrix_world]
def shader(mat):
 nt=mat.node_tree
 nodes=[]
 for n in sorted(nt.nodes,key=lambda k:k.name):
  ins=[]
  for i in n.inputs:
   if i.is_linked or not hasattr(i,'default_value'):continue
   v=scalar(i.default_value)
   if isinstance(v,list):v=[scalar(t)for t in v]
   ins.append((i.identifier,v))
  im=getattr(n,'image',None);nodes.append([n.name,n.bl_idname,ins,getattr(im,'name',None),getattr(getattr(n,'node_tree',None),'name',None),{key:scalar(getattr(n,key))for key in ('operation','extension','interpolation','projection','space','uv_map') if hasattr(n,key)}])
 links=sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier)for l in nt.links)
 return {'nodes':nodes,'links':links}
coll=bpy.data.collections['A5_LANDMARK_HIGH'];studio=bpy.data.collections['A5_RENDER_STUDIO'];sc=bpy.context.scene;sc.view_layers[0].update()
geom={};objects={};materials={};camera={};lights={};all_images={}
def mesh(o):
 m=o.data;h=hashlib.sha256();h.update(floats(a for v in m.vertices for a in v.co))
 for poly in m.polygons:
  h.update(struct.pack('<II?',len(poly.vertices),poly.material_index,poly.use_smooth));h.update(struct.pack('<'+str(len(poly.vertices))+'I',*poly.vertices))
 for edge in m.edges:h.update(struct.pack('<II?',*edge.vertices,edge.use_edge_sharp))
 for lay in m.uv_layers:h.update(lay.name.encode());values=array.array('f',[0.])*(len(m.loops)*2);lay.uv.foreach_get('vector',values);h.update(floats(values))
 mods=[]
 for mod in o.modifiers:
  mods.append([mod.name,mod.type,{k:scalar(getattr(mod,k))for k in ('width','segments','limit_method','angle_limit','harden_normals','affect','show_render')if hasattr(mod,k)}])
 h.update(canon(mods));h.update(canon([q.name for q in m.materials]))
 return h.hexdigest()
for o in sorted(list(coll.objects)+list(studio.objects),key=lambda k:k.name):
 objects[o.name]=[o.type,(o.parent.name if o.parent else None),matrix(o),o.hide_render]
 if o.type=='MESH':geom[o.name]=mesh(o)
 elif o.type=='CAMERA':
  q=o.data;camera[o.name]=[matrix(o),q.type,q.lens,q.sensor_width,q.sensor_height,q.sensor_fit,q.clip_start,q.clip_end,q.shift_x,q.shift_y]
 elif o.type=='LIGHT':
  q=o.data;lights[o.name]=[matrix(o),q.type,q.energy,scalar(q.color),getattr(q,'angle',None),getattr(q,'size',None)]
for m in bpy.data.materials:
 if m.use_nodes and m.node_tree:materials[m.name]=hashb(canon(shader(m)))
for im in bpy.data.images:
 if im.packed_file:all_images[im.name]=[hashb(im.packed_file.data),im.colorspace_settings.name,list(im.size)]
lights['World']=shader(sc.world);settings={'size':[sc.render.resolution_x,sc.render.resolution_y,sc.render.resolution_percentage],'engine':sc.render.engine,'samples':sc.cycles.samples,'denoise':sc.cycles.use_denoising,'transform':sc.view_settings.view_transform,'look':sc.view_settings.look,'exposure':sc.view_settings.exposure,'gamma':sc.view_settings.gamma,'units':[sc.unit_settings.system,sc.unit_settings.scale_length]}
parts={'meshes':geom,'objects':objects,'materials':materials,'packedImages':all_images,'sourceCameras':camera,'lighting':lights,'settings':settings}
doc={'recipe':'position/loop indices/raw UV/sharp edges/smoothing/material slots+shader parameters+texture bytes/parent/matrix; all HIGH meshes and studio ground, six source cameras and illumination; excludes RUNTIME collection and host filenames','version':'1','counts':{k:len(v) for k,v in parts.items()},'components':{k:hashb(canon(v)) for k,v in parts.items()},'combined':hashb(canon(parts))}
av=sys.argv[sys.argv.index('--')+1:];p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args(av);args.out.write_text(json.dumps(doc,indent=2)+'\n',encoding='utf-8');print('Source-appearance fingerprint',doc['combined'])
