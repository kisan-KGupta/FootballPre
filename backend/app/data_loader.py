"""
Data Loader — Loads and processes CSV match data for predictions.
Works standalone without PostgreSQL dependency.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional


class DataLoader:
    """Loads CSV match data and computes team statistics."""

    def __init__(self, data_dir: str = None):
        self.data_dir = Path(data_dir) if data_dir else Path(__file__).parent.parent.parent
        self.matches_df = None
        self.teams = {}
        self.league_standings = {}
        self.load_data()

    def load_data(self):
        """Load the main CSV file."""
        csv_path = self.data_dir / "football_matches_2024_2025.csv"
        if csv_path.exists():
            self.matches_df = pd.read_csv(csv_path)
            self.matches_df['date_utc'] = pd.to_datetime(self.matches_df['date_utc'])
            self.matches_df = self.matches_df.sort_values('date_utc')
            self._build_team_registry()
            self._compute_all_standings()

    def _build_team_registry(self):
        """Build unique team registry from match data."""
        home = self.matches_df[['home_team_id', 'home_team']].rename(
            columns={'home_team_id': 'id', 'home_team': 'name'}
        )
        away = self.matches_df[['away_team_id', 'away_team']].rename(
            columns={'away_team_id': 'id', 'away_team': 'name'}
        )
        all_teams = pd.concat([home, away]).drop_duplicates('id')
        self.teams = {int(row['id']): row['name'] for _, row in all_teams.iterrows()}

    def _compute_all_standings(self):
        """Compute league standings for all competitions."""
        for comp in self.matches_df['competition_code'].unique():
            comp_matches = self.matches_df[
                (self.matches_df['competition_code'] == comp) &
                (self.matches_df['status'] == 'FINISHED')
            ]
            self.league_standings[comp] = self._compute_standings(comp_matches)

    def _compute_standings(self, matches):
        """Compute standings from matches."""
        teams_stats = {}
        for _, m in matches.iterrows():
            ht_id = int(m['home_team_id'])
            at_id = int(m['away_team_id'])
            for tid, is_home in [(ht_id, True), (at_id, False)]:
                if tid not in teams_stats:
                    teams_stats[tid] = {
                        'id': tid,
                        'name': m['home_team'] if is_home else m['away_team'],
                        'played': 0, 'won': 0, 'drawn': 0, 'lost': 0,
                        'gf': 0, 'ga': 0, 'gd': 0, 'points': 0, 'form': []
                    }
                s = teams_stats[tid]
                s['played'] += 1
                if is_home:
                    s['gf'] += int(m['fulltime_home'])
                    s['ga'] += int(m['fulltime_away'])
                    if m['match_outcome'] == 'Home Win':
                        s['won'] += 1; s['points'] += 3; s['form'].append('W')
                    elif m['match_outcome'] == 'Draw':
                        s['drawn'] += 1; s['points'] += 1; s['form'].append('D')
                    else:
                        s['lost'] += 1; s['form'].append('L')
                else:
                    s['gf'] += int(m['fulltime_away'])
                    s['ga'] += int(m['fulltime_home'])
                    if m['match_outcome'] == 'Away Win':
                        s['won'] += 1; s['points'] += 3; s['form'].append('W')
                    elif m['match_outcome'] == 'Draw':
                        s['drawn'] += 1; s['points'] += 1; s['form'].append('D')
                    else:
                        s['lost'] += 1; s['form'].append('L')
                s['gd'] = s['gf'] - s['ga']

        standings = sorted(
            teams_stats.values(),
            key=lambda x: (x['points'], x['gd'], x['gf']),
            reverse=True
        )
        for i, team in enumerate(standings):
            team['position'] = i + 1
            team['form'] = team['form'][-5:]
        return standings

    def get_team_form(self, team_id: int, n: int = 5) -> List[Dict]:
        """Get last N matches for a team."""
        mask = (
            (self.matches_df['home_team_id'] == team_id) |
            (self.matches_df['away_team_id'] == team_id)
        ) & (self.matches_df['status'] == 'FINISHED')
        recent = self.matches_df[mask].sort_values('date_utc', ascending=False).head(n)
        results = []
        for _, m in recent.iterrows():
            is_home = m['home_team_id'] == team_id
            results.append({
                'date': m['date_utc'].isoformat(),
                'competition': m['competition_name'],
                'home_team': m['home_team'],
                'away_team': m['away_team'],
                'home_score': int(m['fulltime_home']),
                'away_score': int(m['fulltime_away']),
                'is_home': bool(is_home),
                'result': 'W' if (is_home and m['match_outcome'] == 'Home Win') or
                          (not is_home and m['match_outcome'] == 'Away Win') else
                          'D' if m['match_outcome'] == 'Draw' else 'L'
            })
        return results

    def get_team_stats(self, team_id: int) -> Dict:
        """Compute aggregated stats for a team."""
        mask = (
            (self.matches_df['home_team_id'] == team_id) |
            (self.matches_df['away_team_id'] == team_id)
        ) & (self.matches_df['status'] == 'FINISHED')
        matches = self.matches_df[mask].sort_values('date_utc', ascending=False)
        if len(matches) == 0:
            return self._default_stats()

        stats = {}
        for label, subset in [('5', matches.head(5)), ('10', matches.head(10))]:
            gs = gc = w = d = l = cs = btts = 0
            for _, m in subset.iterrows():
                is_home = m['home_team_id'] == team_id
                scored = int(m['fulltime_home'] if is_home else m['fulltime_away'])
                conceded = int(m['fulltime_away'] if is_home else m['fulltime_home'])
                gs += scored; gc += conceded
                if conceded == 0: cs += 1
                if scored > 0 and conceded > 0: btts += 1
                if scored > conceded: w += 1
                elif scored == conceded: d += 1
                else: l += 1
            n = len(subset)
            if label == '5':
                stats['goals_scored_avg_5'] = gs / n if n else 1.0
                stats['goals_conceded_avg_5'] = gc / n if n else 1.0
                stats['wins_last_5'] = w
                stats['losses_last_5'] = l
                stats['clean_sheets_5'] = cs
                stats['btts_rate_5'] = btts / n if n else 0.5
                stats['form_points_5'] = (w * 3 + d) / (n * 3) if n else 0.5
            else:
                stats['goals_scored_avg_10'] = gs / n if n else 1.0
                stats['goals_conceded_avg_10'] = gc / n if n else 1.0

        home_m = matches[matches['home_team_id'] == team_id]
        away_m = matches[matches['away_team_id'] == team_id]
        hw = len(home_m[home_m['match_outcome'] == 'Home Win']) if len(home_m) else 0
        aw = len(away_m[away_m['match_outcome'] == 'Away Win']) if len(away_m) else 0
        stats['home_win_rate'] = hw / len(home_m) if len(home_m) else 0.5
        stats['away_win_rate'] = aw / len(away_m) if len(away_m) else 0.3
        stats['elo_rating'] = 1500
        stats['fifa_ranking'] = 50
        stats['squad_market_value'] = 500
        stats['avg_squad_age'] = 27
        return stats

    def get_h2h(self, team_a_id: int, team_b_id: int) -> Dict:
        """Get head-to-head record."""
        mask = (
            ((self.matches_df['home_team_id'] == team_a_id) & (self.matches_df['away_team_id'] == team_b_id)) |
            ((self.matches_df['home_team_id'] == team_b_id) & (self.matches_df['away_team_id'] == team_a_id))
        ) & (self.matches_df['status'] == 'FINISHED')
        h2h_matches = self.matches_df[mask].sort_values('date_utc', ascending=False)
        result = {'total_matches': len(h2h_matches), 'home_wins': 0, 'away_wins': 0, 'draws': 0, 'matches': []}
        for _, m in h2h_matches.iterrows():
            if m['match_outcome'] == 'Draw':
                result['draws'] += 1
            elif m['home_team_id'] == team_a_id:
                if m['match_outcome'] == 'Home Win': result['home_wins'] += 1
                else: result['away_wins'] += 1
            else:
                if m['match_outcome'] == 'Home Win': result['away_wins'] += 1
                else: result['home_wins'] += 1
            result['matches'].append({
                'date': m['date_utc'].isoformat(), 'home_team': m['home_team'],
                'away_team': m['away_team'], 'home_score': int(m['fulltime_home']),
                'away_score': int(m['fulltime_away'])
            })
        return result

    def get_matches_by_league(self, league_code: str, matchday: int = None) -> List[Dict]:
        """Get matches for a specific league."""
        mask = self.matches_df['competition_code'] == league_code
        if matchday:
            mask &= self.matches_df['matchday'] == matchday
        matches = self.matches_df[mask].sort_values('date_utc', ascending=False)
        results = []
        for _, m in matches.iterrows():
            results.append({
                'match_id': int(m['match_id']), 'matchday': int(m['matchday']),
                'date': m['date_utc'].isoformat(), 'status': m['status'],
                'home_team_id': int(m['home_team_id']), 'home_team': m['home_team'],
                'away_team_id': int(m['away_team_id']), 'away_team': m['away_team'],
                'home_score': int(m['fulltime_home']) if pd.notna(m['fulltime_home']) else None,
                'away_score': int(m['fulltime_away']) if pd.notna(m['fulltime_away']) else None,
                'competition': m['competition_name'], 'competition_code': m['competition_code'],
                'match_outcome': m['match_outcome'] if pd.notna(m['match_outcome']) else None,
                'total_goals': int(m['total_goals']) if pd.notna(m['total_goals']) else None,
            })
        return results

    def get_calendar_dates(self) -> List[str]:
        """Get all unique dates on which matches occurred."""
        dates = self.matches_df['date_utc'].dt.strftime('%Y-%m-%d').unique()
        return sorted(list(dates), reverse=True)

    def get_matches_by_date(self, target_date: str) -> List[Dict]:
        """Get all matches for a specific date (YYYY-MM-DD)."""
        mask = self.matches_df['date_utc'].dt.strftime('%Y-%m-%d') == target_date
        matches = self.matches_df[mask].sort_values('date_utc', ascending=True)
        results = []
        for _, m in matches.iterrows():
            results.append({
                'match_id': int(m['match_id']), 'matchday': int(m['matchday']),
                'date': m['date_utc'].isoformat(), 'status': m['status'],
                'home_team_id': int(m['home_team_id']), 'home_team': m['home_team'],
                'away_team_id': int(m['away_team_id']), 'away_team': m['away_team'],
                'home_score': int(m['fulltime_home']) if pd.notna(m['fulltime_home']) else None,
                'away_score': int(m['fulltime_away']) if pd.notna(m['fulltime_away']) else None,
                'competition': m['competition_name'], 'competition_code': m['competition_code'],
            })
        return results

    def get_available_leagues(self) -> List[Dict]:
        """Get list of available leagues."""
        leagues = self.matches_df.groupby(['competition_code', 'competition_name']).agg(
            match_count=('match_id', 'count'), season=('season', 'first')
        ).reset_index()
        return [
            {'code': row['competition_code'], 'name': row['competition_name'],
             'season': row['season'], 'match_count': int(row['match_count'])}
            for _, row in leagues.iterrows()
        ]

    def _default_stats(self):
        return {
            'goals_scored_avg_5': 1.2, 'goals_conceded_avg_5': 1.0,
            'wins_last_5': 2, 'losses_last_5': 1, 'clean_sheets_5': 1,
            'btts_rate_5': 0.5, 'form_points_5': 0.5,
            'goals_scored_avg_10': 1.2, 'goals_conceded_avg_10': 1.0,
            'home_win_rate': 0.5, 'away_win_rate': 0.3,
            'elo_rating': 1500, 'fifa_ranking': 50,
            'squad_market_value': 500, 'avg_squad_age': 27,
        }
