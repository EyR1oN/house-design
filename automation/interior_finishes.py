"""Shared mapping between the source library parts and their grouped GLB roots."""
import re


def replace(n):
    return bool(re.match(
        r'LIB_(?:Curtain_Living_Dining_6[.]72|Living_(?:Art|Media_Console)|Kitchen_(?:Base_|Dishwasher|Fridge|'
        r'Microwave|Dry_Storage|Oven(?!_Housing)|Oven_Housing_(?:Front[02]|Pull|UpperPull)|'
        r'Coffee_(?:Case|Front|Grip)|Peninsula_(?:Body|Drawer|Pull)))', n))


def finish(n, slot):
    if n.startswith('LIB_Dining_Chair_'):
        return 'moss' if slot=='Fabric' else 'oak' if slot=='Gold' else None
    if n.startswith('LIB_Dining_') and slot=='Oak Natural':
        return 'oak'
    if n.startswith('LIB_Living_Corner_Sofa'):
        if 'light' in slot:
            return 'clay'
        if 'dark' in slot:
            return 'moss'
        if 'bed_main_color' in slot:
            return 'oat'
    if n.startswith('LIB_Living_Rug'):
        return 'rug'
    if n.startswith('LIB_Living_Coffee_Table'):
        return 'stone'
    if n.startswith('LIB_Curtain_Living_Dining_'):
        return 'ivory'
    if n in ('Kitchen_CONTINUOUS_L_WORKTOP','Hob_stone_splash',
             'LIB_Kitchen_Coffee_Top','LIB_Kitchen_Coffee_Splash','LIB_Kitchen_Peninsula_Top',
             'LIB_Kitchen_Peninsula_Bridge','R7_TV_Continuous_Plaster','R_L1_KITCHEN_FLOOR_FINISH'):
        return 'stone'
    if n.startswith(('LIB_Kitchen_Peninsula_', 'LIB_Kitchen_Coffee_Blind','LIB_Kitchen_Oven_Housing_Front')):
        return 'dark' if 'Toe' in n or 'Plinth' in n else 'oak'
    if n.startswith(('LIB_Kitchen_Boiler_','R15_Hood_Door','R15_Hood_Cabinet','R15_Hood_Concealing','LIB_Kitchen_Oven_Housing_Side')):
        return 'bronze' if 'Pull' in n or 'Handle' in n else 'linen'
    return None


def in_room(x,y):
    return 6.5 <= x <= 10.41 and 3.91 <= y <= 11.84
