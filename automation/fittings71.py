"""Names shared by the master, placements and web patch."""
import re

IGNITION = 'Proposed electrical point for gas hob ignition only, subject to appliance selection'


def replaced(name):
    return name.startswith(('Entry_relocated_mirror','LIB_Kitchen_Hob','LIB_Kitchen_Coffee_Blind',
        'LIB_Ground_Round_Vanity','LIB_Ground_Vanity_Soap','LIB_F70_Wardrobe','LIB_F70_HookRail',
        'LIB_F70_Ceramic','LIB_Kitchen_Boiler_Pull','LIB_Kitchen_Boiler_Front','R15_Hood_Door_',
        'LIB_Ground_Shower_Cube')) or name=='LIB_Ground_Shower' or bool(re.fullmatch(
        r'LIB_F69_(Pan[012]|HobCase|Bar[01][012]|Coffee[012]|Drainer|Bowls|DrainCase|Waste|Dishwasher|Cold[012]|Tall|OvenBase|Store[01][01]|MW|Oven)',name))
