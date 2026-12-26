"""Original procedural Blender animation, RM brand edition. Author Rachit Mishra."""
import bpy, math, sys, os
from mathutils import Vector
from pathlib import Path
kind=int(sys.argv[sys.argv.index('--')+1]); out=Path(sys.argv[sys.argv.index('--')+2]);out.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;s.render.engine='BLENDER_WORKBENCH';s.render.resolution_x=540;s.render.resolution_y=960;s.render.resolution_percentage=100
s.render.fps=12;s.frame_start=1;s.frame_end=288;s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=86
s.world=bpy.data.worlds.new('Studio');s.world.color=(.035,.045,.041)
s.view_settings.view_transform='Standard';sh=s.display.shading;sh.light='STUDIO';sh.studio_light='paint.sl';sh.color_type='MATERIAL';sh.show_shadows=True;sh.show_cavity=True;sh.cavity_type='BOTH';sh.curvature_ridge_factor=1.2;sh.curvature_valley_factor=1.1;sh.show_specular_highlight=True;sh.background_type='WORLD';s.display.render_aa='FXAA'
def mat(name,c):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);return m
green=mat('Bottle green',(.024,.35,.22));mint=mat('Mint',(.34,.70,.54));paper=mat('Paper',(.92,.90,.86));dark=mat('Charcoal',(.065,.078,.078));gold=mat('Warm brass',(.78,.58,.28));taupe=mat('Warm stone',(.58,.49,.39));grey=mat('Muted gray',(.29,.34,.32))
def mesh(name,m,parent=None):
 o=bpy.context.object;o.name=name;o.data.materials.append(m);o.parent=parent
 for p in o.data.polygons:p.use_smooth=True
 return o
def cube(name,loc,dim,m,parent=None,b=.07):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc);o=mesh(name,m,parent);o.dimensions=dim;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if b: mod=o.modifiers.new('Rounded edges','BEVEL');mod.width=b;mod.segments=4;o.modifiers.new('Normal','WEIGHTED_NORMAL')
 return o
def cyl(name,loc,r,d,m,parent=None,r2=None):
 bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=r,radius2=r if r2 is None else r2,depth=d,location=loc);o=mesh(name,m,parent);mod=o.modifiers.new('Rounded edges','BEVEL');mod.width=.035;mod.segments=3;return o
def empty(name,loc):
 o=bpy.data.objects.new(name,None);s.collection.objects.link(o);o.location=loc;return o
def k(o,f,loc=None,rot=None,scale=None):
 if loc is not None:o.location=loc;o.keyframe_insert('location',frame=f)
 if rot is not None:o.rotation_euler=rot;o.keyframe_insert('rotation_euler',frame=f)
 if scale is not None:o.scale=scale;o.keyframe_insert('scale',frame=f)
def point(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
def camera(fr,loc,target,orth=None):
 cam.location=loc;point(cam,target);cam.keyframe_insert('location',frame=fr);cam.keyframe_insert('rotation_euler',frame=fr)
 if orth:cam.data.ortho_scale=orth;cam.data.keyframe_insert('ortho_scale',frame=fr)
# Ground is a subtle graphic surface, product and journey objects physically modeled.
cube('Studio floor',(0,0,-.22),(200,200,.3),dark,b=0)
bpy.ops.object.camera_add(location=(6,-10,7));cam=bpy.context.object;cam.name='Editorial studio camera';cam.data.type='ORTHO';cam.data.ortho_scale=7.2;s.camera=cam
if kind==16:
 # Distinct packaging silhouettes and tactile trim, no brand mark or third-party design.
 a=empty('Rounded bottle',(-1.9,0,.16));cyl('Bottle body',(0,0,.99),.56,1.9,green,a);cyl('Shoulder',(0,0,2.05),.55,.3,green,a,.29);cyl('Neck',(0,0,2.30),.29,.21,green,a);cyl('Brass closure',(0,0,2.47),.32,.18,gold,a);cyl('Paper band',(0,0,1.01),.567,.67,paper,a);cyl('Stand A',(0,0,-.09),.82,.16,grey,a)
 b=empty('Tall rectangular carton',(0,0,.16));cube('Carton',(0,0,1.28),(1.04,.8,2.56),paper,b);cube('Green band',(0,-.421,.85),(1.02,.04,.68),green,b,.018);cube('Foil strip',(0,-.445,1.76),(.76,.025,.035),gold,b,.007);cyl('Stand B',(0,0,-.09),.82,.16,grey,b)
 c=empty('Low round jar',(1.9,0,.16));cyl('Glass jar',(0,0,.7),.65,1.37,taupe,c);cyl('Lid',(0,0,1.45),.69,.2,dark,c);cyl('Minimal mark',(0,0,.68),.658,.38,mint,c);cyl('Stand C',(0,0,-.09),.82,.16,grey,c)
 for o,x in [(a,-1.9),(b,0),(c,1.9)]:
  for fr,z,rot in [(1,.16,-.45),(48,.16,.05),(96,.19,.55),(144,.16,1.1),(192,.16,1.65),(240,.16,2.3),(288,.16,2.75)]:k(o,fr,(x,0,z),(0,0,rot))
 camera(1,(4,-11,6.1),(0,0,1.2),7.4);camera(48,(2.4,-11,5.6),(0,0,1.16),6.6);camera(96,(.2,-10,4.7),(0,0,1.2),6.8);camera(144,(-2.8,-10,6.2),(0,0,1.25),6.9);camera(192,(-4,-10,5.1),(0,0,1.25),7);camera(240,(-1,-11,6),(0,0,1.1),7.3);camera(288,(2,-11,6.1),(0,0,1.15),7.1)
else:
 # Two coffee cups travel along visibly distinct service journeys.
 for x in [-1.55,1.55]:
  cube('Journey lane',(x,0,.04),(2.48,7,.12),grey,b=.03)
  for j,y in enumerate([-2.35,0,2.35]):
   cube('Stage pad',(x,y,.13),(1.7,.94,.09),mint if x<0 else taupe,b=.10)
 for x in [-1.55,1.55]:
  for y in [-1.2,1.2]:cube('Connector',(x,y,.14),(.13,1.45,.025),green if x<0 else gold,b=.005)
 def cup(name,x):
  o=empty(name,(x,-2.35,.2));cyl('Cup',(0,0,.54),.39,1.05,paper,o,.53);cyl('Coffee lid',(0,0,1.11),.55,.11,dark,o);cyl('Sleeve',(0,0,.54),.438,.37,green,o,.48);return o
 a=cup('Clear journey',-1.55);b=cup('Uncertain journey',1.55)
 for fr,ya,xb,yb in [(1,-2.35,1.55,-2.35),(48,-2.35,1.55,-2.35),(96,-1.15,1.55,-1.15),(144,0,1.91,-.8),(192,1.2,1.17,.2),(240,2.35,1.55,1.35),(288,2.35,1.55,2.35)]:
  k(a,fr,(-1.55,ya,.2));k(b,fr,(xb,yb,.2))
 camera(1,(3,-8,10),(0,0,.55),10.0);camera(96,(2,-6,12),(0,0,.45),9.8);camera(192,(0,-3,13),(0,0,.35),9.6);camera(288,(-2,-6,11),(0,0,.45),9.8)
s.frame_set(1);s.render.filepath=str(out/'frame_');bpy.ops.wm.save_as_mainfile(filepath=str(out/'scene.blend'));bpy.ops.render.render(animation=True)
