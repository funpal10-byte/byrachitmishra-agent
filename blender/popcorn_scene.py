"""Original, silent 9:16 popcorn pricing visual. Run only in a fresh Blender file.
blender --background --factory-startup --python blender/popcorn_scene.py -- --out preview/popcorn.blend
Then render the animation with Blender; no external assets, paid tools or audio.
"""
import bpy, math, random, sys, argparse
from mathutils import Vector
from pathlib import Path

def material(name, color, rough=.48):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    node=m.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value=(*color,1)
    node.inputs["Roughness"].default_value=rough
    return m

def point_at(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def build():
    # Start in a new scene. Never delete user objects or alter their previous scene.
    scene=bpy.data.scenes.new("RM | Popcorn price choices")
    bpy.context.window.scene=scene
    scene.render.engine="BLENDER_EEVEE_NEXT" if bpy.app.version >= (4,2,0) else "BLENDER_EEVEE"
    scene.render.resolution_x=1080; scene.render.resolution_y=1920; scene.render.resolution_percentage=100
    scene.render.fps=24; scene.frame_start=1; scene.frame_end=168
    scene.world=bpy.data.worlds.new("RM studio world")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.09,.09,.09,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value=.4
    bg=material("Bottle green",(.012,.12,.085)); cream=material("Ivory",(.92,.85,.67))
    gold=material("Popcorn",(.98,.72,.25)); lightgold=material("Popcorn highlights",(.99,.91,.66))
    accent=material("Copper",(.8,.27,.075)); white=material("Price text",(.97,.97,.93))
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.03)); bpy.context.object.data.materials.append(bg)
    # Orthographic camera looks down slightly on three stepped sizes.
    bpy.ops.object.camera_add(location=(0,-12,8.2)); cam=bpy.context.object; point_at(cam,(0,0,1.1))
    cam.data.type="ORTHO"; cam.data.ortho_scale=8.7; scene.camera=cam
    def label(body,loc,size,mat):
        bpy.ops.object.text_add(location=loc); o=bpy.context.object
        o.data.body=body; o.data.align_x="CENTER"; o.data.align_y="CENTER"; o.data.size=size
        o.rotation_euler=cam.rotation_euler; o.data.materials.append(mat)
        return o
    label("WHICH SIZE WOULD YOU BUY?",(0,0,3.85),.37,white)
    label("ILLUSTRATIVE PRICES",(0,-.4,3.38),.20,white)
    rng=random.Random(2027)
    for x,height,r,price,n in [(-1.72,1.2,.54,"INR 180",24),(0,1.65,.65,"INR 320",31),(1.72,2.08,.75,"INR 350",38)]:
        bpy.ops.mesh.primitive_cone_add(vertices=64,radius1=r*.72,radius2=r,depth=height,location=(x,0,height/2))
        bucket=bpy.context.object; bucket.name="Bucket "+price; bucket.data.materials.append(cream)
        bevel=bucket.modifiers.new("Soft edges","BEVEL"); bevel.width=.03; bevel.segments=3
        bpy.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=.025,location=(x,0,height))
        bpy.context.object.data.materials.append(accent)
        for i in range(n):
            theta=rng.uniform(0,math.tau); dist=rng.uniform(0,r*.87)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=rng.uniform(.09,.14),location=(x+math.cos(theta)*dist,math.sin(theta)*dist,height+rng.uniform(-.025,.21)))
            o=bpy.context.object; o.scale=(1.15,.85,1); o.data.materials.append(gold if i%3 else lightgold)
        label(price,(x,-.8,.29),.29,accent if x==1.72 else white)
    tag=label("ONLY INR 30 MORE",(0,-2.8,.18),.32,white)
    tag.scale=(.01,)*3; tag.keyframe_insert(data_path="scale",frame=1)
    tag.keyframe_insert(data_path="scale",frame=72)
    tag.scale=(1,)*3; tag.keyframe_insert(data_path="scale",frame=92)
    for loc,power,size in [((-3,-5,8),1200,5),((4,-2,5),850,4),((1,4,7),1500,3)]:
        bpy.ops.object.light_add(type="AREA",location=loc); l=bpy.context.object
        l.data.energy=power; l.data.shape="DISK"; l.data.size=size; point_at(l,(0,0,1))
    scene.frame_set(1)
    return scene

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--out")
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    scene=build()
    if args.out:
        out=Path(args.out).expanduser().resolve()
        if out.exists(): raise SystemExit("Refusing to overwrite "+str(out))
        out.parent.mkdir(parents=True,exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out))
