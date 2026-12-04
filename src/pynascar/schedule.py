# src/pynascar/schedule.py
import warnings
import pandas as pd
import requests
from .caching import load_schedule, save_schedule
from .config import get_settings
from .definitions import track_type

# endpoint for race list
#https://cf.nascar.com/cacher/2023/race_list_basic.json

def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


class Schedule:
    '''
    
    Class to handle fetching and storing race data for a specific year and series ID.
    Attributes:
        year (int): The year of the race season.
        series_id (int): The ID of the NASCAR series (1 for Cup Series, 2 for Xfinity, 3 for Truck Series).
        
    '''
    
    def __init__(self, year, series_id, use_cache=None):
        # "1" and 1.0 mean series 1: the feed's keys and series_id values are ints.
        self.year = _as_int(year)
        self.series_id = _as_int(series_id)
        self.races = []
        self.data = pd.DataFrame()
        # If not explicitly set, inherit from global set_options(cache_enabled=...) setting
        self.use_cache = use_cache if use_cache is not None else get_settings().cache_enabled
        self.fetch_races()

    def fetch_races(self):
        """Fetch the race list for the specified year and series ID."""
        cached = None
        if self.use_cache:
            cached = load_schedule(year=self.year, series_id=self.series_id)
            if cached is not None and not self._needs_refresh(cached):
                self._set(cached)
                return

        race_list = self._download()
        if not race_list:
            # A cached list that is out of date still beats an empty one.
            if cached is not None:
                self._set(cached)
            return

        print(f"Fetching data for Year:{self.year} Series:{self.series_id}")
        data = pd.DataFrame(race_list)
        if "race_date" in data.columns:
            # race_date is US Eastern wall-clock time with no offset.
            local = pd.to_datetime(data["race_date"], errors="coerce")
            data["scheduled_at"] = local.dt.tz_localize(
                "America/New_York", ambiguous="NaT", nonexistent="NaT"
            ).dt.tz_convert("UTC")
        self._set(data)
        self.races = race_list
        # Written after every download, so use_cache=False refreshes the file too.
        save_schedule(self.data, year=self.year, series_id=self.series_id)

    def _set(self, data: pd.DataFrame) -> None:
        data = data.copy()
        if "scheduled_at" in data.columns:
            # A csv cache hands the timestamps back as text.
            data["scheduled_at"] = pd.to_datetime(data["scheduled_at"], errors="coerce", utc=True)
        if "track_name" in data.columns:
            # Set on every load, so a list cached before a track was added to
            # the map, or changed type, is not left with the old answer.
            data["track_type"] = [track_type(name, self.year) for name in data["track_name"]]
        self.data = data
        self.races = data.to_dict(orient="records")

    def _download(self):
        """The series' rows from the season file, or from the per-series file."""
        base = "https://cf.nascar.com/cacher"
        rows = None
        season = self._get_json(f"{base}/{self.year}/race_list_basic.json")
        if isinstance(season, dict):
            rows = [
                race for race in season.get(f"series_{self.series_id}") or []
                if race.get("series_id") == self.series_id
            ]
            # The file for 2017 holds the 2018 season.
            if any(race.get("race_season") not in (None, self.year) for race in rows):
                rows = None
        if not rows:
            # Next season's file is published per series months before the
            # season file stops returning 403.
            series = self._get_json(f"{base}/{self.year}/{self.series_id}/race_list_basic.json")
            if isinstance(series, list):
                rows = series
        if not rows:
            warnings.warn(f"No race list found for {self.year} series {self.series_id}")
        return rows

    @staticmethod
    def _get_json(url):
        try:
            response = requests.get(url, timeout=15)
        except requests.RequestException:
            return None
        if response.status_code != 200:
            return None
        try:
            return response.json()
        except ValueError:
            return None

    @staticmethod
    def _finished(df: pd.DataFrame) -> pd.Series:
        """Rows for races that have been run.

        total_race_time is filled in once a race is official. winner_driver_id
        is not enough on its own: files before 2020 have no such column, and
        the 2022 file leaves it null for 21 completed races.
        """
        finished = pd.Series(False, index=df.index)
        marked = False
        if "total_race_time" in df.columns:
            finished |= df["total_race_time"].fillna("").astype(str).str.strip() != ""
            marked = True
        if "winner_driver_id" in df.columns:
            finished |= df["winner_driver_id"].notna()
            marked = True
        if not marked and "scheduled_at" in df.columns:
            finished = pd.to_datetime(df["scheduled_at"], errors="coerce", utc=True) <= pd.Timestamp.now(tz="UTC")
        return finished

    def _needs_refresh(self, cached: pd.DataFrame) -> bool:
        """True when the cached list predates a race it still shows as upcoming."""
        if cached.empty or "scheduled_at" not in cached.columns:
            return True
        when = pd.to_datetime(cached["scheduled_at"], errors="coerce", utc=True)
        return bool((~self._finished(cached) & (when <= pd.Timestamp.now(tz="UTC"))).any())

    def completed_races(self):
        """Return a list of completed races."""
        return self._names_and_ids(self.get_finished_races())

    def remaining_races(self):
        """Return a list of remaining races."""
        return self._names_and_ids(self.get_remaining_races())

    @staticmethod
    def _names_and_ids(df: pd.DataFrame):
        if df.empty:
            return [], []
        return df['race_name'].tolist(), df['race_id'].tolist()

    def most_recent_race(self) -> pd.DataFrame:
        """Return a DataFrame with a single row for the most recent completed race."""
        return self.get_finished_races().head(1)
    
    def next_race(self) -> pd.DataFrame:
        """Return a DataFrame with a single row for the next scheduled race."""
        return self.get_remaining_races().head(1)

    def get_finished_races(self) -> pd.DataFrame:
        """
        Return a DataFrame with all completed races.
        """
        df = self.data.copy()
        if df.empty:
            return df

        completed = self._finished(df)
        df = df[completed]
        if df.empty:
            return df
        return df.sort_values("scheduled_at", ascending=False)
    
    def get_remaining_races(self) -> pd.DataFrame:
        """
        Return a DataFrame with all remaining races.
        """
        df = self.data.copy()
        if df.empty:
            return df

        remaining = ~self._finished(df)
        df = df[remaining]
        if df.empty:
            return df
        return df.sort_values("scheduled_at", ascending=True)

    