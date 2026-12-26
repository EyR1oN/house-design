"""Shared Blender / viewer rules for the private rooms. Lengths in metres."""
import re
from math import radians

REPLACED = ('LIB_Door_L2_', 'LIB_Bedroom_Wardrobe_', 'LIB_Child_Wardrobe',
    'LIB_Bedroom_Nightstand_', 'LIB_Child_Nightstand','Wardrobe_Slider_', 'Slider_',
    'LIB_Closet_West_', 'LIB_Closet_North','LIB_Closet_South',
    'LIB_Office_Printer_Sideboard','LIB_Office_Weight_Cabinet',
    'LIB_Bedroom_Art','LIB_Child_Art')

def finish(n,m):
    m=m.removeprefix('WEB_')
    if n.startswith('L2_') and m=='Brushed brass':
        return 'graphite' if n.startswith(('L2_127','L2_130','L2_096')) else 'pewter'
    if n.startswith('LIB_Office_Monitor_') and 'gold' in m.lower():return 'graphite'
    if n=='Walls' or (n.startswith('R_L2_') and 'Warm_Plaster' in m):return 'ivory'
    if n in ('PART_R_L2_FLOOR','Bath_Wall_Cladding') or n.startswith(('Upper_bath_','Bath_wall_grout','Bath_window_')):
        if 'Warm_Stone' in m or m=='floor':return 'stone'
        if 'Taupe' in m:return 'case'
    if n.startswith(('LIB_Office_Desk_', 'LIB_Child_Desk_Wooden')) or n=='LIB_Child_Desk':
        return {'Material.002':'oak','Material.005':'graphite','Material.011':'dark'}.get(m)
    if n.startswith('LIB_Office_Wall_Shelf_'):return 'oak'
    if n in ('Office_acoustic_panel','Office_training_mat','PART_DESIGN_Office') and 'Sage' in m:return 'sage'
    if n.startswith(('LIB_Office_Curtain_', 'LIB_Curtain_Bedroom_')):return 'oat'
    if n.startswith('LIB_Bedroom_Bed'):
        return {'Material.008':'linen','Material.007':'moss','Material.006':'milk',
                'Material.004':'oat','Material.009':'linen','Material.010':'milk'}.get(m)
    if n.startswith('LIB_Child_Single_Bed'):
        return {'renk2':'oak','closet handle':'oak','bed_fabric 2':'oat',
                'bed_fabric':'sage','Embroidered Fabric':'milk'}.get(m)
    if n.startswith(('LIB_Child_Desk_Chair','LIB_Bedroom_Vanity_Chair')):
        return {'Fabric':'moss' if 'Child' in n else 'linen','Gold':'pewter'}.get(m)
    if n.startswith('LIB_Child_Plush_Toy'):return 'clay'
    if n.startswith(('LIB_Upper_Hall_Runner','LIB_Bedroom_Rug','LIB_Child_Play_Rug')):return 'rug'
    if n.startswith('R12_Vanity_'):
        if 'Pull' in n:return 'pewter'
        return 'putty' if 'Front' in n else 'oak'
    if n.startswith('R12_Round_Mirror_Frame'):return 'pewter'
    if n.startswith('LIB_Bedroom_Makeup_Vanity'):return 'putty' if m=='Marble' else 'oak'
    if n.startswith('LIB_Child_Task_Lamp'):return 'thyme'
    if n.startswith('LIB_Office_Task_Lamp'):return 'graphite'
    if n.startswith('LIB_Upper_Bath_Vanity') and 'chrome' in m:return 'pewter'
    if n.startswith('LIB_Upper_Bath_Tub'):
        if 'chrome' in m.lower():return 'pewter'
        if m=='fabric':return 'sage'
    if n.startswith(('LIB_Upper_Bath_Hanging_Towel','LIB_Upper_Bath_Towels')):return 'moss'
    if n.startswith('LIB_Upper_Bath_Linen_Shelf'):return 'oak'
    if n in ('Bath_mat','PART_DESIGN_Upper_Bath') and 'Linen' in m:return 'rug'
    if n.startswith('LIB_Upper_Bath_Towel_Radiator'):return 'dark'

def motion(n):
    drawer=re.match(r'R12_Vanity_Drawer_[A-Za-z]+_(\d_\d)',n)
    if drawer:
        return dict(cabinet_motion=[.248,0.,0.,0.,0.,0.,0.],cabinet_group='Vanity74_'+drawer[1],
                    label_uk='Шухляда туалетного столика')
    return {}

def balcony(side):
    x,y,angle,name = ((10.637,.502,-65,'кабінету') if side=='FRONT' else
                      (7.953,12.020,65,'спальні'))
    # In the office the open leaf points west-northwest and closes north.
    return dict(cabinet_group='Balcony'+side,door_leaf=True,label_uk='Двері на балкон '+name,
                cabinet_motion=[x,y,0.,0.,1.,0.,radians(angle)])
