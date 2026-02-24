import bpy
import webbrowser
from mathutils import Vector
from bpy.app.handlers import persistent

# --- PRESETS ---
JIGGLE_PRESETS = {
    'BREASTS': {'stiff': 0.15, 'damp': 0.72, 'infl': 0.15, 'icon': 'HEART', 'keys': ['breast', 'pecho', 'boob']},
    'BUTT':    {'stiff': 0.35, 'damp': 0.82, 'infl': 0.10, 'icon': 'MOD_CLOTH', 'keys': ['butt', 'culo', 'rear', '尻']},
}

# --- PHYSICS ENGINE ---
@persistent
def jiggle_handler(scene):
    obj = bpy.context.object
    if not obj or obj.type != 'ARMATURE' or obj.mode != 'POSE': return
    
    active_bones = [b for b in scene.jiggle_active_bones.split(",") if b]
    for bone_name in active_bones:
        pb = obj.pose.bones.get(bone_name)
        if not pb or "j_stiff" not in pb: continue
        
        stiff = max(0.001, min(pb["j_stiff"], 1.0))
        damp = max(0.0, min(pb["j_damp"], 0.99))
        
        matrix_world = obj.matrix_world @ pb.matrix
        head_pos = matrix_world.to_translation()
        target_pos = Vector(pb.get("j_target", head_pos))
        velocity = Vector(pb.get("j_vel", [0,0,0]))
        
        if not pb.get("j_init", False):
            pb["j_target"], pb["j_init"] = head_pos, True
            continue

        accel = (head_pos - target_pos) * stiff
        velocity += accel
        velocity *= damp
        target_pos += velocity

        pb["j_target"], pb["j_vel"] = target_pos, velocity
        diff = target_pos - head_pos
        local_diff = matrix_world.inverted().to_quaternion() @ diff
        
        pb.rotation_quaternion.x += local_diff.z * pb["j_infl"]
        pb.rotation_quaternion.z -= local_diff.x * pb["j_infl"]

# --- OPERATORS ---
class JIGGLE_OT_manager(bpy.types.Operator):
    bl_idname = "jiggle.manager"
    bl_label = "Jiggle Manager"
    action: bpy.props.StringProperty()
    bone_name: bpy.props.StringProperty("")
    p_type: bpy.props.StringProperty("")

    def execute(self, context):
        scene, obj = context.scene, context.object
        active_set = {n for n in scene.jiggle_active_bones.split(",") if n}
        
        if self.action in ["ADD_SMART", "RESET_BONE"]:
            bones = [obj.pose.bones.get(self.bone_name)] if self.bone_name else context.selected_pose_bones
            for pb in bones:
                if not pb: continue
                chosen = self.p_type if self.p_type else 'BREASTS'
                if self.action == "ADD_SMART":
                    for p_n, p_d in JIGGLE_PRESETS.items():
                        if any(k in pb.name.lower() for k in p_d['keys']):
                            chosen = p_n
                            break
                conf = JIGGLE_PRESETS[chosen]
                pb["j_stiff"], pb["j_damp"], pb["j_infl"] = conf['stiff'], conf['damp'], conf['infl']
                for key, val in [("j_stiff", 1.0), ("j_damp", 1.0), ("j_infl", 2.0)]:
                    pb.id_properties_ui(key).update(min=0.0, max=val, soft_min=0.0, soft_max=val)
                pb["j_target"], pb["j_vel"], pb["j_init"] = [0,0,0], [0,0,0], False
                active_set.add(pb.name)

        elif self.action == "REMOVE":
            if self.bone_name in active_set: active_set.remove(self.bone_name)
            pb = obj.pose.bones.get(self.bone_name)
            if pb:
                pb.rotation_quaternion = (1,0,0,0)
                for k in ["j_stiff", "j_damp", "j_infl", "j_target", "j_vel", "j_init"]:
                    if k in pb: del pb[k]

        elif self.action == "STOP":
            if jiggle_handler in bpy.app.handlers.frame_change_post:
                bpy.app.handlers.frame_change_post.remove(jiggle_handler)
            for b_n in active_set:
                pb = obj.pose.bones.get(b_n)
                if pb: 
                    pb.rotation_quaternion = (1,0,0,0)
                    for k in ["j_stiff", "j_damp", "j_infl", "j_target", "j_vel", "j_init"]:
                        if k in pb: del pb[k]
            active_set.clear()

        scene.jiggle_active_bones = ",".join(sorted(list(active_set)))
        for area in context.screen.areas: area.tag_redraw()
        return {'FINISHED'}

class JIGGLE_OT_info(bpy.types.Operator):
    bl_idname = "jiggle.info"
    bl_label = "Addon Credits"
    
    def draw(self, context):
        layout = self.layout
        layout.label(text="Jiggle Physics v1.0", icon='SOLO_ON')
        layout.label(text="Created by: Dani blender")
        layout.label(text="Specialized in Breasts & Butt physics.")
        layout.operator("jiggle.open_link", text="Visit Channel", icon='URL')

    def execute(self, context):
        return context.window_manager.invoke_props_dialog(self, width=300)

class JIGGLE_OT_open_link(bpy.types.Operator):
    bl_idname = "jiggle.open_link"
    bl_label = "Open YouTube"
    def execute(self, context):
        webbrowser.open("https://www.youtube.com/@daniblender")
        return {'FINISHED'}

# --- UI PANEL ---
class JIGGLE_PT_Main(bpy.types.Panel):
    bl_label = "Jiggle Physics v1.0"
    bl_idname = "VIEW3D_PT_jiggle_v1"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Jiggle'

    def draw(self, context):
        layout = self.layout
        scene, obj = context.scene, context.object

        row = layout.row(align=True)
        row.label(text="by Dani blender", icon='USER')
        row.operator("jiggle.info", text="", icon='INFO') # Botón pequeño de Info

        layout.separator()

        box = layout.box()
        box.label(text="Presets (Auto-detect):", icon='RESTRICT_SELECT_OFF')
        row = box.row(align=True)
        for name, data in JIGGLE_PRESETS.items():
            op = row.operator("jiggle.manager", text=name, icon=data['icon'])
            op.action, op.p_type = "ADD_SMART", name

        if scene.jiggle_active_bones:
            layout.label(text="Active Bone List:", icon='BONE_DATA')
            for b_name in scene.jiggle_active_bones.split(","):
                if not b_name: continue
                pb = obj.pose.bones.get(b_name)
                if not pb or "j_stiff" not in pb: continue
                
                b_box = layout.box()
                row = b_box.row(align=True)
                row.label(text=b_name)
                res = row.operator("jiggle.manager", text="", icon='FILE_REFRESH')
                res.action, res.bone_name = "RESET_BONE", b_name
                dele = row.operator("jiggle.manager", text="", icon='TRASH')
                dele.action, dele.bone_name = "REMOVE", b_name

                col = b_box.column(align=True)
                col.prop(pb, '["j_stiff"]', text="Stiffness", slider=True)
                col.prop(pb, '["j_damp"]', text="Damping", slider=True)
                col.prop(pb, '["j_infl"]', text="Influence", slider=True)

        layout.separator()
        col = layout.column(align=True)
        col.operator("jiggle.start", text="Start Physics", icon='PLAY')
        col.operator("jiggle.manager", text="Clear & Reset All", icon='X').action = "STOP"

class JIGGLE_OT_start(bpy.types.Operator):
    bl_idname = "jiggle.start"
    bl_label = "Start Jiggle"
    def execute(self, context):
        if jiggle_handler not in bpy.app.handlers.frame_change_post:
            bpy.app.handlers.frame_change_post.append(jiggle_handler)
        return {'FINISHED'}

def register():
    bpy.utils.register_class(JIGGLE_OT_manager)
    bpy.utils.register_class(JIGGLE_OT_start)
    bpy.utils.register_class(JIGGLE_OT_info)
    bpy.utils.register_class(JIGGLE_OT_open_link)
    bpy.utils.register_class(JIGGLE_PT_Main)
    bpy.types.Scene.jiggle_active_bones = bpy.props.StringProperty(default="")

if __name__ == "__main__":
    register()
