"""Method roles, student settings and job layout for the v4 single-image confirmation."""

SEEDS = (613, 727, 839, 947, 1051)
MULTIPLIER = 0.25
REPLAY_RANK = "replay_region_rank"
RET_CONTROL = "control_region_ret"

MAIN = "replay_region_ret"
VFIXED = "replay_region_ret_vfixed"
DONOR = "replay_region_ret_donor"
METHODS = frozenset((MAIN, VFIXED, DONOR))
ROLES = {"main": MAIN, "comparator": "crop_replay", "strongest_aircraft": "region_sdd",
         "fixed_mismatch": VFIXED, "cross_image_donor": DONOR}

RESOLUTIONS = {"mnv3l": 352, "effb0": 256}
SETTINGS = tuple((dataset, "dinov2", student)
                 for dataset in ("cub", "aircraft") for student in RESOLUTIONS)
GROUP_LAYOUT = {
    "main": (SETTINGS, (MAIN, ROLES["comparator"], ROLES["strongest_aircraft"])),
    "mechanism": (tuple(key for key in SETTINGS if key[2] == "mnv3l"), (VFIXED, DONOR)),
}
