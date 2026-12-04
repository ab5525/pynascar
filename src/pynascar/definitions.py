

tracks_map = {
    "Darlington Raceway": "intermediate",
    "World Wide Technology Raceway": "intermediate",
    "Homestead-Miami Speedway": "intermediate",
    "Bowman Gray Stadium": "short track",
    "Richmond Raceway": "short track",
    "Auto Club Speedway": "superspeedway",
    "Road America": "road course",
    "North Wilkesboro Speedway": "short track",
    "Las Vegas Motor Speedway": "intermediate",
    "Los Angeles Memorial Coliseum": "short track",
    "Sonoma Raceway": "road course",
    "Daytona International Speedway": "superspeedway",
    "Dover Motor Speedway": "intermediate",
    "Talladega Superspeedway": "superspeedway",
    "Rockingham Speedway": "intermediate",
    "Charlotte Motor Speedway": "intermediate",
    "Michigan International Speedway": "superspeedway",
    "Mid-Ohio Sports Car Course": "road course",
    "New Hampshire Motor Speedway": "short track",
    "DAYTONA Road Course": "road course",
    "Pocono Raceway": "superspeedway",
    "Knoxville Raceway": "short track",
    "Portland International Raceway": "road course",
    "Nashville Superspeedway": "intermediate",
    "Watkins Glen International": "road course",
    "Circuit of The Americas": "road course",
    "Iowa Speedway": "short track",
    "Dover International Speedway": "intermediate",
    "Lime Rock Park": "road course",
    "Bristol Motor Speedway": "short track",
    "Indianapolis Motor Speedway": "superspeedway",
    "Chicago Street Race": "road course",
    "Autódromo Hermanos Rodríguez": "road course",
    "Charlotte Motor Speedway Road Course": "road course",
    "Lucas Oil Indianapolis Raceway Park": "short track",
    "The Milwaukee Mile": "intermediate",
    "Indianapolis Motor Speedway Road Course": "road course",
    "Texas Motor Speedway": "intermediate",
    "Atlanta Motor Speedway": "superspeedway",
    "Milwaukee Mile Speedway": "intermediate",
    "Kansas Speedway": "intermediate",
    "Bristol Motor Speedway Dirt": "short track",
    "Martinsville Speedway": "short track",
    "Phoenix Raceway": "short track",
    # Former names and tracks that have left or joined the schedule
    "Kentucky Speedway": "intermediate",
    "Chicagoland Speedway": "intermediate",
    "Gateway Motorsports Park": "intermediate",
    "World Wide Technology Raceway at Gateway": "intermediate",
    "ISM Raceway": "short track",
    "Phoenix International Raceway": "short track",
    "Richmond International Raceway": "short track",
    "Eldora Speedway": "short track",
    "Canadian Tire Motorsport Park": "road course",
    "Daytona International Speedway Road Course": "road course",
    "San Diego Street Course": "road course",
    "Grand Prix of St. Petersburg": "road course"
}

tracks_by_type = {
    "superspeedway": [
        "Auto Club Speedway",
        "Daytona International Speedway",
        "Talladega Superspeedway",
        "Michigan International Speedway",
        "Pocono Raceway",
        "Indianapolis Motor Speedway",
        "Atlanta Motor Speedway"
    ],
    "intermediate": [
        "Darlington Raceway",
        "World Wide Technology Raceway",
        "Homestead-Miami Speedway",
        "Las Vegas Motor Speedway",
        "Rockingham Speedway",
        "Charlotte Motor Speedway",
        "Nashville Superspeedway",
        "Dover Motor Speedway",
        "Dover International Speedway",
        "The Milwaukee Mile",
        "Milwaukee Mile Speedway",
        "Texas Motor Speedway",
        "Kansas Speedway",
        "Kentucky Speedway",
        "Chicagoland Speedway",
        "Gateway Motorsports Park",
        "World Wide Technology Raceway at Gateway"
    ],
    "short track": [
        "Bowman Gray Stadium",
        "Richmond Raceway",
        "North Wilkesboro Speedway",
        "Los Angeles Memorial Coliseum",
        "New Hampshire Motor Speedway",
        "Knoxville Raceway",
        "Iowa Speedway",
        "Bristol Motor Speedway",
        "Lucas Oil Indianapolis Raceway Park",
        "Bristol Motor Speedway Dirt",
        "Martinsville Speedway",
        "Phoenix Raceway",
        "ISM Raceway",
        "Phoenix International Raceway",
        "Richmond International Raceway",
        "Eldora Speedway"
    ],
    "road course": [
        "Road America",
        "Sonoma Raceway",
        "Mid-Ohio Sports Car Course",
        "DAYTONA Road Course",
        "Portland International Raceway",
        "Watkins Glen International",
        "Circuit of The Americas",
        "Lime Rock Park",
        "Chicago Street Race",
        "Autódromo Hermanos Rodríguez",
        "Charlotte Motor Speedway Road Course",
        "Indianapolis Motor Speedway Road Course",
        "Canadian Tire Motorsport Park",
        "Daytona International Speedway Road Course",
        "San Diego Street Course",
        "Grand Prix of St. Petersburg"
    ]
}

# Tracks whose type changed: (last season of the old type, old type), oldest
# first. tracks_map and tracks_by_type hold the current type.
former_track_types = {
    # Reprofiled before the 2022 season and raced as a drafting track since.
    "Atlanta Motor Speedway": [(2021, "intermediate")],
}


def track_type(track_name, year=None):
    """Type of a track in a given season, or its current type when year is None."""
    if year is not None:
        for last_season, old_type in former_track_types.get(track_name, ()):
            try:
                if int(year) <= last_season:
                    return old_type
            except (TypeError, ValueError):
                break
    return tracks_map.get(track_name, "unknown")
