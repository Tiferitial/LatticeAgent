from typing import Optional
def validate_design(relative_density:Optional[float], wall_thickness:Optional[float]):
    if relative_density is None:
        return {
            "passed":False,
            "warning":""
        }
    if not (0.05 <= relative_density <= 0.6):
        return {
            "passed":False,
            "warning":""
        }
    if wall_thickness is not None:
        if wall_thickness <0.3:
            return {
            "passed":False,
            "warning":""
        }
    if relative_density < 0.1:
        return {
            "passed":True,
            "warning":"相对密度较低，自支撑能力弱"
        }
    return {
            "passed":True,
            "warning":""
        }

