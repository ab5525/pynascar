from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, Optional, List
import pandas as pd
import math
import time
import warnings

from .caching import load_df, load_drivers_df, save_drivers_df
from .schedule import Schedule
from .race import Race

def _analyze_laps(
    laps_df: pd.DataFrame, driver_id: Optional[int] = None,
) -> Dict[int, Dict]:
    """Compute the field-wide speed comparisons once for each race."""
    required_columns = ['driver_id', 'Lap', 'lap_speed']
    if laps_df.empty or not set(required_columns).issubset(laps_df.columns):
        return {}

    # Work on a narrow copy; callers may reuse the original telemetry frame.
    laps = laps_df[required_columns].copy()
    by_lap = laps.groupby('Lap')['lap_speed']
    laps['leader_lap'] = laps['lap_speed'] == by_lap.transform('max')
    laps['speed_rank'] = by_lap.rank(ascending=False, method='min')

    if driver_id is not None:
        laps = laps[laps['driver_id'] == driver_id]

    # Keep Series reductions for the same rounding/NA behavior as Driver's
    # original calculations. Unmapped cars still contribute to the lap ranks.
    return {
        driver_key: {
            'avg_lap_speed': rows['lap_speed'].mean(),
            'fastest_lap': rows['lap_speed'].max(),
            'total_laps': rows['Lap'].max(),
            'leader_laps': int(rows['leader_lap'].sum()),
            'avg_speed_rank': rows['speed_rank'].mean(),
        }
        for driver_key, rows in laps.groupby('driver_id', sort=False)
    }


@dataclass
class Driver:
    """Streamlined driver class with clean, normalized data."""
    driver_id: int
    name: Optional[str] = None
    team: Optional[str] = None
    car_number: Optional[str] = None
    manufacturer: Optional[str] = None
    race_data: Dict[int, Dict] = field(default_factory=dict)  # race_id -> metrics
    pit_stops_df: pd.DataFrame = field(default_factory=pd.DataFrame)

    def add_race_data(
        self, race: Race, race_id: int, *, exhibition: bool = False,
        _lap_analysis: Optional[Dict[int, Dict]] = None
    ) -> None:
        """Extract all driver data from a Race object.

        exhibition marks a non-points race (the Clash, a Duel, the All-Star
        weekend), which the season statistics do not count as a start.
        """
        race_metrics = {'race_id': race_id, 'exhibition': bool(exhibition)}

        # Basic results and driver info
        self._add_results_data(race, race_metrics)
        
        # Stage results  
        self._add_stage_data(race, race_metrics)
        
        # Driver performance stats
        self._add_driver_stats(race, race_metrics)
        
        # Lap analysis
        self._add_lap_analysis(race, race_metrics, _lap_analysis)
        
        # Pit stops
        self._add_pit_data(race, race_id, race_metrics)

        # Store with current driver info
        race_metrics.update({
            'driver_name': self.name,
            'team': self.team,
            'car_number': self.car_number,
            'manufacturer': self.manufacturer
        })
        self.race_data[race_id] = race_metrics

    def _add_results_data(self, race: Race, race_metrics: dict) -> None:
        """Add basic results data and update driver info."""
        res = race.results.results
        if res.empty or 'driver_id' not in res.columns:
            return

        driver_row = res[res['driver_id'] == self.driver_id]
        if driver_row.empty:
            return

        # A driver can be listed twice: a withdrawn entry (position 0) and the
        # car actually raced. Take the one that ran.
        ran = driver_row[pd.to_numeric(driver_row.get('finishing_position'), errors='coerce') >= 1]
        row = (ran if not ran.empty else driver_row).iloc[0]

        # Update driver info from latest race data
        for attr, col in [('name', 'driver_name'), ('team', 'team'), 
                         ('car_number', 'car_number'), ('manufacturer', 'manufacturer')]:
            val = row.get(col)
            if pd.notna(val) and str(val).strip():
                setattr(self, attr, val)

        # Add race results (all already normalized in race.py)
        for col in ['finishing_position', 'starting_position', 'laps_completed', 
                   'points', 'playoff_points', 'qualifying_position', 'qualifying_speed']:
            race_metrics[col] = row.get(col)

    def _add_stage_data(self, race: Race, race_metrics: dict) -> None:
        """Add stage results (already have race_id and driver_id)."""
        for stage_num in [1, 2, 3]:
            stage_df = getattr(race.results, f'stage_{stage_num}', pd.DataFrame())
            if not stage_df.empty and 'driver_id' in stage_df.columns:
                stage_row = stage_df[stage_df['driver_id'] == self.driver_id]
                if not stage_row.empty:
                    s = stage_row.iloc[0]
                    race_metrics[f'stage{stage_num}_position'] = s.get('finishing_position', s.get('position'))
                    stage_points = s.get('stage_points')
                    race_metrics[f'stage{stage_num}_points'] = stage_points if pd.notna(stage_points) else s.get('points')

    def _add_driver_stats(self, race: Race, race_metrics: dict) -> None:
        """Add driver performance stats (already normalized)."""
        if not hasattr(race, 'driver_data'):
            return
            
        # Basic driver stats
        if hasattr(race.driver_data, 'drivers') and not race.driver_data.drivers.empty:
            stats_row = race.driver_data.drivers[race.driver_data.drivers['driver_id'] == self.driver_id]
            if not stats_row.empty:
                row = stats_row.iloc[0]
                for col in row.index:
                    if col not in ['driver_id', 'race_id', 'driver_name'] and pd.notna(row[col]):
                        race_metrics[col] = row[col]

        # Advanced stats
        adv_df = getattr(race.driver_data, 'driver_stats_advanced', pd.DataFrame())
        if not adv_df.empty and 'driver_id' in adv_df.columns:
            adv_row = adv_df[adv_df['driver_id'] == self.driver_id]
            if not adv_row.empty:
                row = adv_row.iloc[0]
                for col in row.index:
                    if col not in ['driver_id', 'race_id', 'driver_name'] and pd.notna(row[col]):
                        race_metrics[col] = row[col]

    def _add_lap_analysis(
        self, race: Race, race_metrics: dict,
        lap_analysis: Optional[Dict[int, Dict]] = None,
    ) -> None:
        """Use the shared race analysis, or calculate it for standalone calls."""
        if lap_analysis is None:
            lap_analysis = _analyze_laps(race.telemetry.lap_times, self.driver_id)
        race_metrics.update(lap_analysis.get(self.driver_id, {}))

    def _add_pit_data(self, race: Race, race_id: int, race_metrics: dict) -> None:
        """Add pit stop data (already has driver_id and race_id)."""
        pit_df = race.telemetry.pit_stops
        if pit_df.empty or 'driver_id' not in pit_df.columns:
            return

        # Filter to this driver (driver_id already mapped in race.py)
        driver_pits = pit_df[pit_df["driver_id"] == self.driver_id].copy()
        if not driver_pits.empty:
            # Tag the copied rows so season pit stops can be filtered by race.
            driver_pits["race_id"] = race_id
            self.pit_stops_df = pd.concat([self.pit_stops_df, driver_pits], ignore_index=True)
            
            # Add race metrics
            race_metrics["total_pit_stops"] = len(driver_pits)
            
            # Find pit time column and calculate average
            pit_time_cols = ["pit_time", "Pit Time", "total_duration"]
            pit_time_col = next((c for c in pit_time_cols if c in driver_pits.columns), None)
            if pit_time_col:
                race_metrics["avg_pit_time"] = pd.to_numeric(driver_pits[pit_time_col], errors="coerce").mean()

    def compute_season_stats(self) -> pd.Series:
        """Compute season-level statistics."""
        if not self.race_data:
            return pd.Series(dtype="float64")

        every_race = pd.DataFrame(list(self.race_data.values()))
        # An exhibition race is not a start, so it stays out of the counts
        # and averages. Its points still count: the Duels pay them.
        df = every_race
        if 'exhibition' in df.columns:
            df = df[~df['exhibition'].eq(True)]
        # race_id is a label; its average means nothing.
        numeric_cols = df.select_dtypes(include=['number']).columns.drop('race_id', errors='ignore')

        # Basic averages
        stats = df[numeric_cols].mean()
        
        # Special calculations
        stats['total_races'] = len(df)
        
        if 'points' in every_race.columns:
            stats['total_points'] = every_race['points'].sum()
        if 'playoff_points' in every_race.columns:
            stats['total_playoff_points'] = every_race['playoff_points'].sum()
        if 'finishing_position' in df.columns:
            stats['wins'] = (df['finishing_position'] == 1).sum()
            stats['top5s'] = (df['finishing_position'] <= 5).sum()
            stats['top10s'] = (df['finishing_position'] <= 10).sum()
        if 'leader_laps' in df.columns:
            stats['total_leader_laps'] = df['leader_laps'].sum()
        if 'passes_green_flag' in df.columns:
            stats['total_passes_green_flag'] = df['passes_green_flag'].sum()
        if 'passed_green_flag' in df.columns:
            stats['total_passed_green_flag'] = df['passed_green_flag'].sum()

        return stats

    def to_dict(self) -> Dict:
        """Convert to dictionary for DataFrame creation."""
        season_stats = self.compute_season_stats()

        return {
            'driver_id': self.driver_id,
            'driver_name': self.name,
            'team': self.team,
            'car_number': self.car_number,
            'manufacturer': self.manufacturer,
            **season_stats.to_dict()
        }


@dataclass
class DriversData:
    """Streamlined container for season driver data."""
    year: int
    series_id: int
    drivers: Dict[int, Driver] = field(default_factory=dict)
    race_ids: List[int] = field(default_factory=list)
    exhibition_race_ids: List[int] = field(default_factory=list)

    @classmethod
    def build(
        cls,
        year: int,
        series_id: int,
        use_cache_only: bool = True,
        sleep_seconds: int = 10,
        reload_cache: bool = False
    ) -> 'DriversData':
        """Build DriversData for a season."""
        instance = cls(year=year, series_id=series_id)

        # Get finished races
        schedule = Schedule(year, series_id)
        finished_races = schedule.get_finished_races()
        if finished_races is None or finished_races.empty:
            return instance

        race_id_col = 'race_id' if 'race_id' in finished_races.columns else 'id'
        race_ids = pd.to_numeric(finished_races[race_id_col], errors='coerce').dropna().astype(int).tolist()
        instance.race_ids = race_ids
        # race_type_id is 1 for a points race. The Clash, the Duels and the
        # All-Star weekend are 2.
        if 'race_type_id' in finished_races.columns:
            race_type = pd.to_numeric(finished_races['race_type_id'], errors='coerce')
            instance.exhibition_race_ids = pd.to_numeric(
                finished_races.loc[race_type.notna() & (race_type != 1), race_id_col], errors='coerce'
            ).dropna().astype(int).tolist()
        exhibitions = set(instance.exhibition_race_ids)

        # Schedule returns newest first. Process oldest first so current
        # driver information comes from the latest nonblank result.
        not_cached = 0
        for race_id in reversed(race_ids):
            try:
                # Check cache first
                results_cached = load_df("results", year=year, series_id=series_id, race_id=race_id)
                if (results_cached is None or results_cached.empty) and use_cache_only:
                    not_cached += 1
                    continue

                should_reload = reload_cache or (results_cached is None or results_cached.empty)
                race = Race(year, series_id, race_id, live=False, reload=should_reload)
                
                if should_reload and sleep_seconds > 0:
                    time.sleep(sleep_seconds)

                # Process drivers from results (driver_id already clean)
                res = race.results.results
                if res.empty or 'driver_id' not in res.columns:
                    continue

                # Entries that never took the start are listed with position
                # 0. They did not race, so they get no row for this race: one
                # would count as a start, a top five and a top ten.
                if 'finishing_position' in res.columns:
                    res = res[pd.to_numeric(res['finishing_position'], errors='coerce') >= 1]
                driver_ids = pd.to_numeric(res['driver_id'], errors='coerce').dropna().astype(int).unique()
                
                lap_analysis = _analyze_laps(race.telemetry.lap_times)
                for driver_id in driver_ids:
                    if driver_id not in instance.drivers:
                        instance.drivers[driver_id] = Driver(driver_id=driver_id)
                    instance.drivers[driver_id].add_race_data(
                        race, race_id, exhibition=race_id in exhibitions,
                        _lap_analysis=lap_analysis
                    )

            except Exception as e:
                print(f"Error processing race {race_id}: {e}")
                continue

        if not_cached:
            warnings.warn(
                f"{not_cached} of {len(race_ids)} finished races are not in the cache and were skipped. "
                "Pass use_cache_only=False to fetch them.",
                stacklevel=2,
            )
        return instance

    def to_dataframe(self, min_participation: float = 0.2) -> pd.DataFrame:
        """Convert to season summary DataFrame."""
        if not self.drivers:
            return pd.DataFrame()

        rows = [driver.to_dict() for driver in self.drivers.values()]
        df = pd.DataFrame(rows)

        # Apply minimum participation filter
        points_races = len(set(self.race_ids) - set(self.exhibition_race_ids))
        if min_participation > 0 and points_races:
            min_races = max(1, math.ceil(min_participation * points_races))
            df = df[df['total_races'].fillna(0) >= min_races]

        return df

    def race_dataframe(self, race_id: int) -> pd.DataFrame:
        """Get DataFrame for a specific race."""
        rows = []
        for driver in self.drivers.values():
            race_data = driver.race_data.get(race_id)
            if race_data:
                rows.append({
                    'driver_id': driver.driver_id,
                    'driver_name': driver.name,
                    'team': driver.team,
                    'car_number': driver.car_number,
                    'manufacturer': driver.manufacturer,
                    **race_data
                })
        
        df = pd.DataFrame(rows)
        if df.empty:
            return df

        # Add normalized speed
        if 'avg_lap_speed' in df.columns and df['avg_lap_speed'].notna().any():
            max_speed, min_speed = df['avg_lap_speed'].max(), df['avg_lap_speed'].min()
            if max_speed != min_speed:
                df['norm_speed'] = (df['avg_lap_speed'] - min_speed) / (max_speed - min_speed)
            else:
                df['norm_speed'] = 1.0

        return df

    def all_races_dataframe(self) -> pd.DataFrame:
        """Get all races combined into single DataFrame."""
        if not self.race_ids:
            return pd.DataFrame()
            
        frames = [self.race_dataframe(race_id) for race_id in self.race_ids]
        frames = [f for f in frames if not f.empty]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    def driver_season_dataframe(self, driver_id: int) -> pd.DataFrame:
        """Get all race data for a specific driver."""
        driver = self.drivers.get(driver_id)
        if not driver or not driver.race_data:
            return pd.DataFrame()

        rows = []
        for race_id, race_data in sorted(driver.race_data.items()):
            rows.append({
                'driver_id': driver_id,
                'driver_name': driver.name,
                'team': driver.team,
                'car_number': driver.car_number,
                'manufacturer': driver.manufacturer,
                **race_data
            })

        return pd.DataFrame(rows)

    def get_driver(self, driver_id: int) -> Optional[Driver]:
        """Get specific driver."""
        return self.drivers.get(driver_id)

    def driver_pit_stops(self, driver_id: int, race_id: Optional[int] = None) -> pd.DataFrame:
        """Get pit stops for a driver."""
        driver = self.drivers.get(driver_id)
        if not driver or driver.pit_stops_df.empty:
            return pd.DataFrame()
            
        df = driver.pit_stops_df.copy()
        if race_id is not None:
            df = df[df['race_id'] == race_id]
        return df