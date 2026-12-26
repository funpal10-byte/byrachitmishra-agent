"""Original geometric studio props for monthly Instagram production; no external media."""
import bpy,sys,math,random
from mathutils import Vector
from pathlib import Path
kind,out=sys.argv[sys.argv.index('--')+1:]
out=Path(out)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES';s.cycles.samples=20;s.cycles.use_denoising=False
s.render.resolution_x=1080;s.render.resolution_y=760;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.filepath=str(out)
s.world=bpy.data.worlds.new('Studio');s.world.use_nodes=True
s.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.12,.12,1)
s.world.node_tree.nodes['Background'].inputs[1].default_value=.45
def mat(n,c):
 m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);m.use_nodes=True;m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*c,1);return m
green=mat('RM bottle green',(.005,.15,.075));paper=mat('RM paper',(.82,.80,.74));dark=mat('RM charcoal',(.018,.022,.025));gold=mat('Popcorn',(.95,.71,.28));orange=mat('Copper',(.58,.13,.04))
def paint(m):
 o=bpy.context.object;o.data.materials.append(m);return o
def cube(loc,scale,m):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=paint(m);o.scale=scale
 bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);mod=o.modifiers.new('Rounded edges','BEVEL');mod.width=.035;mod.segments=3;return o
def cup(x,h,r,m):
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=r*.7,radius2=r,depth=h,location=(x,0,h/2));return paint(m)
def point(o,x):o.rotation_euler=(Vector(x)-o.location).to_track_quat('-Z','Y').to_euler()
def panel(x,z,m,w=1.6,h=2):
 return cube((x,0,z),(w,.13,h),m)
cube((0,0,-.12),(200,200,.2),dark)
if kind=='popcorn':
 rng=random.Random(27)
 for x,h,r in [(-1.7,1.2,.55),(0,1.65,.66),(1.7,2.1,.75)]:
  o=cup(x,h,r,paper);o.data.materials.append(orange)
  for p in o.data.polygons:
   if len(p.vertices)==4 and int((math.atan2(p.center.y,p.center.x)+math.pi)/math.tau*16)%2==0:p.material_index=1
  for i in range(36):
   a=rng.uniform(0,math.tau);d=rng.uniform(0,r*.85)
   bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=rng.uniform(.09,.14),location=(x+math.cos(a)*d,math.sin(a)*d,h+rng.uniform(.02,.25)));paint(gold if i%4==0 else paper)
elif kind=='coffee':
 for x,h,r,m in [(-1.25,1.62,.65,paper),(1.25,1.92,.68,green)]:
  cup(x,h,r,m);bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=r*1.04,depth=.14,location=(x,0,h+.05));paint(dark)
elif kind=='premium':
 cube((-1.35,0,.8),(1.7,1.2,1.6),paper);cube((1.35,0,.8),(1.7,1.2,1.6),green)
 cube((1.35,-.64,.9),(1.22,.03,.06),paper)
elif kind=='identity':
 cube((-1.3,0,.85),(1.5,1.1,1.7),green);bpy.ops.mesh.primitive_uv_sphere_add(radius=.8,location=(1.25,0,.85));paint(paper)
elif kind=='price':
 for x,m in [(-1.25,paper),(1.25,green)]: panel(x,1.0,m,w=1.95,h=1.5)
elif kind=='menu':
 panel(-1.2,1.2,paper,w=2.2,h=2.4);panel(1.2,1.2,paper,w=2.2,h=2.4)
 for x in [-1.2,1.2]:
  for j in range(5):cube((x,-.1,1.9-j*.31),(1.7,.04,.065),green if j==2 else dark)
elif kind=='ai':
 for x,m in [(-1.2,paper),(1.2,green)]:
  panel(x,1.1,m,w=2,h=2.2)
  for j in range(4):cube((x,-.10,1.8-j*.44),(1.50,.05,.10),dark if x<0 else paper)
else: raise SystemExit('Unimplemented scene: '+kind)
bpy.ops.object.camera_add(location=(0,-10,6.2));cam=bpy.context.object;point(cam,(0,0,1.08));cam.data.type='ORTHO';cam.data.ortho_scale=6.1;s.camera=cam
for pos,power,size in [((-4,-4,7),1100,5),((4,-2,5),800,4),((1,4,6),1200,3)]:
 bpy.ops.object.light_add(type='AREA',location=pos);l=bpy.context.object;l.data.energy=power;l.data.shape='DISK';l.data.size=size;point(l,(0,0,1))
bpy.ops.render.render(write_still=True)
