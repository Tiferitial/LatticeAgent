LATTICE_PARAMS = {
    "gyroid": {"C1": 0.60, "n": 1.60, "C2": 0.40, "m": 1.50},
    "diamond": {"C1": 0.63, "n": 1.50, "C2": 0.45, "m": 1.50},
    "iwp": {"C1": 0.92, "n": 1.60, "C2": 0.35, "m": 1.50},
    "schwarz p": {"C1": 1.00, "n": 1.84, "C2": 0.35, "m": 1.50},
    "bcc": {"C1": 0.20, "n": 2.0, "C2": 0.30, "m": 1.5},
    "bccz": {"C1": 0.30, "n": 2.0, "C2": 0.35, "m": 1.5},
    "fcc": {"C1": 0.30, "n": 1.0, "C2": 0.30, "m": 1.0},
    "octet": {"C1": 0.60, "n": 1.5, "C2": 0.40, "m": 1.5},
}

def get_lattice (name:str):
    return LATTICE_PARAMS.get(name.lower())

def calculate_modulus (E_s:float, relative_density:float, lattice_type:str)->float:
    aim_lattice = get_lattice(lattice_type)
    if aim_lattice:
        E_1 = aim_lattice["C1"] * E_s * (relative_density ** aim_lattice["n"])
        return E_1
    return None

def calculate_yield_strength (Y_s:float, relative_density:float, lattice_type:str)->float:
    aim_lattice = get_lattice(lattice_type)
    if aim_lattice:
        Y_1 = Y_s * (relative_density** aim_lattice["m"]) * aim_lattice["C2"]
        return Y_1
    return None