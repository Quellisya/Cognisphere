# Blender --background meridian-loom.blend --python extract_sections.py -- [out_dir]
# Section polylines are intersections of actual EVALUATED triangles; no imagined wall layers are added.
import bpy,json,sys,math
from mathutils import Vector as V
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1]).resolve() if '--' in sys.argv else Path(__file__).resolve().parent
deps=bpy.context.evaluated_depsgraph_get()
def clipline(p,q,box):
    # Liang–Barsky clipping to the declared drawing window, in its own printed metres.
    x,y=p;dx=q[0]-x;dy=q[1]-y;a0=0.;a1=1.
    for d,w in [(-dx,x-box[0]),(dx,box[2]-x),(-dy,y-box[1]),(dy,box[3]-y)]:
        if abs(d)<1.e-10:
            if w<0:return None
            continue
        v=w/d
        if d<0:a0=max(a0,v)
        else:a1=min(a1,v)
    if a0>=a1-1e-7:return None
    return [x+dx*a0,y+dy*a0,x+dx*a1,y+dy*a1]
def section(tag,choose,normal,distance,transform,limits,local=False):
    lines={}
    for o in bpy.context.scene.objects:
        if o.type!='MESH' or not choose(o):continue
        eo=o.evaluated_get(deps);m=eo.to_mesh();m.calc_loop_triangles()
        points=[v.co.copy() if local else eo.matrix_world@v.co for v in m.vertices]
        for tr in m.loop_triangles:
            p=[points[i] for i in tr.vertices]; dd=[normal.dot(v)-distance for v in p]; hits=[]
            if min(dd)>0 or max(dd)<0: continue
            for i,j in [(0,1),(1,2),(2,0)]:
                if abs(dd[i])<1e-8:hits.append(p[i])
                if dd[i]*dd[j]<0:hits.append(p[i].lerp(p[j],dd[i]/(dd[i]-dd[j])))
            if len(hits)!=2 or (hits[1]-hits[0]).length<1e-7:continue
            cut=clipline(transform(hits[0]),transform(hits[1]),limits)
            if cut is None:continue
            cut=[round(v,4) for v in cut]
            if cut[:2]>cut[2:]:cut=cut[2:]+cut[:2]
            mat=m.materials[tr.material_index].name.split(' | ')[0]
            lines[(mat,tuple(cut))]=1
        eo.to_mesh_clear()
    return {'bounds':limits,'units':'m','segments':[[m,*c]for m,c in sorted(lines)],'evaluated_segments':len(lines)}
a=math.radians(6.65);nr=V((math.cos(a),0,math.sin(a)))
rs=section('ring',lambda o:o.name.startswith(('R01.spine','R01.armor','R01.keys','R01.registers')),V((-math.sin(a),0,math.cos(a))),0,lambda p:(p.y,nr.dot(p)),[-3.18,43.94,3.18,48.26],True)
wsel=lambda o:o.name.startswith(('C02 |','C02b |','C04b |'))
win=section('window',wsel,V((1,0,0)),5.471,lambda p:(p.y,p.z),[-31.63,4.89,-30.43,6.24])
entry=section('door',wsel,V((1,0,0)),.691,lambda p:(p.y,p.z),[-31.65,2.97,-28.35,7.06])
for k,d in [('ring',rs),('window',win),('entry',entry)]:
    if d['evaluated_segments']<12:raise RuntimeError('Empty section: '+k)
doc={'method':'Cut actual evaluated Blender triangles, clipped to meter dimensions; coordinates are in plane.','ring':rs,'window':win,'entry':entry}
(out/'sections.json').write_text(json.dumps(doc,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
print('A4 EVALUATED SECTIONS',[(k,doc[k]['evaluated_segments'])for k in ('ring','window','entry')])

