import re
import os
import unicodedata
import warnings

# src/utils.py
# Utility functions for NASCAR data processing
# Can add regex patterns for validation or other utility functions as needed
def get_series_id(name):
    match name:
        case 'Cup Series':
            return 1
        case 'Xfinity':
            return 2
        case 'Truck Series':
            return 3
        case _:
            warnings.warn(f"Unknown series name: {name}, returning Cup Series ID")
            print(f'Options are: Cup Series, Xfinity, Truck Series')
            return 1
        
def get_series_name(series_id):
    match series_id:
        case 1:
            return 'Cup Series'
        case 2:
            return 'Xfinity'
        case 3:
            return 'Truck Series'
        case _:
            warnings.warn(f"Unknown series ID: {series_id}, returning Cup Series name")
            return 'Cup Series'


# Build name map from results, stripping symbols for matching
def _clean_name(name):
    if name is None:
        return None
    
    cleaned = str(name).strip()
    cleaned = re.sub(r'^[*#†‡§¶\s]+', '', cleaned)
    # Markers stack in either order: "Shane Van Gisbergen # (P)", "Corey Day(i) (P)".
    while True:
        stripped = re.sub(r'[*#†‡§¶\s]+$', '', cleaned)
        stripped = re.sub(r'\s*\([^)]*\)\s*$', '', stripped)
        if stripped == cleaned:
            break
        cleaned = stripped
    return cleaned.strip()

name_mappings = {
    "Daniel Suárez": "Daniel Suarez",
    "John H. Nemechek": "John Hunter Nemechek",
    "Ricky Stenhouse Jr": "Ricky Stenhouse Jr.",
    "Martin Truex Jr": "Martin Truex Jr.",
    "Dale Earnhardt Jr": "Dale Earnhardt Jr."
    
}

def normalize_name(name):
    cleaned = _clean_name(name)
    if cleaned in name_mappings:
        return name_mappings[cleaned]
    return cleaned


_NAME_SUFFIXES = {'jr', 'sr', 'ii', 'iii', 'iv'}

def surname_key(name):
    """Last name, lower-cased, without accents, punctuation or a Jr/II/III suffix.

    For checking that two feeds mean the same person when they spell the name
    differently: "Corey LaJoie" / "Corey Lajoie", "Ray Black II" / "Ray Black Jr".
    Returns '' for a missing or blank name.
    """
    if name is None or name != name:  # None, NaN
        return ''
    cleaned = _clean_name(name)
    plain = unicodedata.normalize('NFKD', cleaned).encode('ascii', 'ignore').decode().lower()
    words = [w for w in re.sub(r'[^a-z0-9\s]', '', plain).split() if w not in _NAME_SUFFIXES]
    return words[-1] if words else ''
