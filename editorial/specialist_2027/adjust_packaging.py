import bpy,sys
from pathlib import Path
s=bpy.context.scene;cam=s.camera
for fc in cam.data.animation_data.action.fcurves:
 if fc.data_path=='ortho_scale':
  for kp in fc.keyframe_points:
   kp.co.y*=1.45;kp.handle_left.y*=1.45;kp.handle_right.y*=1.45
s.frame_set(1)
s.render.filepath=str(Path.cwd()/'renders/16wide'/'frame_')
bpy.ops.wm.save_as_mainfile(filepath=str(Path.cwd()/'renders/16wide'/'scene.blend'))
