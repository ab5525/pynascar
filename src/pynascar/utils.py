import re
import os
import warnings

# src/utils.py
# Utility functions for NASCAR data processing
# Can add regex patterns for validation or other utility functions as needed
SERIES_IDS = {'Cup Series': 1, 'Xfinity': 2, 'Truck Series': 3}
SERIES_NAMES = {series_id: name for name, series_id in SERIES_IDS.items()}


def _lookup(table, key):
    try:
        return table.get(key)
    except TypeError:  # unhashable key
        return None


def get_series_id(name):
    series_id = _lookup(SERIES_IDS, name)
    if series_id is None:
        warnings.warn(f"Unknown series name: {name}, returning Cup Series ID")
        print('Options are: Cup Series, Xfinity, Truck Series')
        return 1
    return series_id


def get_series_name(series_id):
    name = _lookup(SERIES_NAMES, series_id)
    if name is None:
        warnings.warn(f"Unknown series ID: {series_id}, returning Cup Series name")
        return 'Cup Series'
    return name


# Build name map from results, stripping symbols for matching
def _clean_name(name):
    if name is None:
        return None
    
    cleaned = str(name).strip()
    cleaned = re.sub(r'^[*#†‡§¶\s]+', '', cleaned)
    cleaned = re.sub(r'[*#†‡§¶\s]+$', '', cleaned)
    cleaned = re.sub(r'\s*\([^)]*\)\s*$', '', cleaned)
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
