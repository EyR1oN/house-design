"""Shared first-floor finish and movement rules for the model and browser."""
import re
from math import radians

def replaced(name):
    return name.startswith(('LIB_Door_L1_WC_DOOR','LIB_Door_L1_LAUNDRY_DOOR',
        'LIB_Door_L1_KITCHEN_DOOR','LIB_Door_STORAGE','LIB_Entry_Wardrobe_',
        'LIB_Curtain_Living_Dining_','LIB_Ground_WC_Overtoilet_Cabinet_Library_')) or name=='LIB_Laundry_Linen_Upper'


def finish(n,m):
    if n=='Walls' or (n.startswith(('R_L1_', 'R3_Stair_Wall','R_L2_STAIR_')) and 'Warm_Plaster' in m):
        return 'ivory'
    if n.startswith(('R_L2_STAIR_INFILL','R_L2_STAIR_REVEAL')):return 'ivory'
    if n.startswith(('R_STAIR_Flight','R_STAIR_Oak_grip')):return 'oak'
    if n.startswith('R_STAIR_Rail_bracket'):return 'dark'
    if 'Warm_Stone' in m and (n.startswith(('R_L1_','R3_Shower','LIB_Laundry_')) or n in ('PART_R_L1_FLOOR','Bath_Wall_Cladding')):return 'stone'
    if n.startswith('LIB_Entry_Bench'):return 'moss' if 'boucl' in m else 'bronze'
    if n.startswith('LIB_Entry_Rug'):return 'rug'
    if n.startswith('LIB_Door_L1_ENTRY_DOOR_'):
        if 'nickel' in m:return 'bronze'
        if 'SteelLeaf' in n:return 'oak'
        return 'dark'
    if n.startswith('LIB_Understair_Bookcase'):return 'oak'
    if n.startswith('LIB_Understair_Drawer_Cabinet'):return 'bronze' if '2nd_' in m else 'linen'
    if n.startswith(('R9_Tower','LIB_Laundry_Linen_','R11_Side_')):
        if 'Pull' in n or 'Handle' in n:return 'bronze'
        if 'Toe' in n:return 'dark'
        if 'Front' in n or 'Upper_Door' in n or 'Tower_Side' in n:return 'linen'
        return 'oak'
    if n.startswith('LIB_Ground_Round_Vanity_Grip'):return 'bronze'
    if n.startswith('LIB_Ground_Round_Vanity_Drawer'):return 'oak'
    if n.startswith('LIB_Ground_Shower_Hanging_Towel'):return 'moss'
    if n.startswith('LIB_Ground_Shower_Cube') or n=='LIB_Ground_Shower':return 'bronze' if 'nerez' in m else None
    if n.startswith('LIB_Ground_Round_Vanity_Tap') and 'chrome' in m:return 'bronze'
    if n.startswith(('R3_Shower_', 'PART_DESIGN_WC')) and 'Greige' in m:return 'stone'
    return None


def moves(n):
    def slide(key,label,x=0,y=0):
        return dict(cabinet_group=key,label_uk=label,cabinet_motion=[x,y,0.,0.,0.,0.,0.])
    def hinge(key,label,x,y,deg):
        return dict(cabinet_group=key,label_uk=label,cabinet_motion=[x,y,0.,0.,1.,0.,radians(deg)])
    if n.startswith('LIB_Door_L1_TERRACE_DOOR_'):
        return dict(hinge('TerraceDoor','Двері на терасу',6.953,12.020,65),door_leaf=True)
    if n.startswith('LIB_Door_L1_ENTRY_DOOR_') and not n.endswith(('SteelFrame','Saddle')):
        return dict(hinge('FrontDoor','Вхідні двері',8.701,1.898,-90),door_leaf=True)
    if n.startswith(('LIB_Laundry_Linen_Bin','LIB_Laundry_Linen_Slat','LIB_Laundry_Linen_Handle')):
        return slide('WashBin','Кошик для білизни',-.37)
    if n.startswith(('LIB_Laundry_Linen_Upper_Door','LIB_Laundry_Linen_Upper_Pull')):
        return hinge('WashLinen','Шафа для рушників',9.891,2.635,87)
    if n.startswith(('R9_Tower_Upper_Front','R9_Tower_Upper_Pull')):
        return hinge('WashTop','Шафа над сушаркою',9.687,3.755,-87)
    if n.startswith('R11_Side_Pantry_Sliding_'):
        return slide('Pantry'+n[-1],'Розсувна шафа',.258 if n.endswith('0') else -.258)
    if n.startswith('R11_Side_Vegetable_'):
        return slide('Basket'+n.split('_')[4],'Висувний кошик',y=-.19)
    return {}
