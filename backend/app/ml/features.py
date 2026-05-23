"""
Feature Engineering Pipeline
Transforms raw match/team data into ML-ready feature vectors.
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta


class FeatureEngineer:
    """
    Builds feature vectors for match prediction from historical data.
    
    Features include:
    - Elo ratings & FIFA rankings
    - Recent form (last 5/10 matches)
    - Goals scored/conceded averages
    - Expected goals (xG) trends
    - Home/away performance splits
    - Head-to-head record
    - Tournament stage context
    - Squad strength indicators
    """

    # Stage importance weighting
    STAGE_WEIGHTS = {
        "group": 1.0,
        "round_of_16": 1.3,
        "quarter_final": 1.5,
        "semi_final": 1.8,
        "third_place": 1.2,
        "final": 2.0,
        "qualifier": 0.8,
    }

    TOURNAMENT_TYPE_WEIGHTS = {
        "world_cup": 2.0,
        "continental": 1.5,
        "nations_league": 1.2,
        "qualifier": 1.0,
        "friendly": 0.6,
    }

    def build_match_features(
        self,
        home_stats: Dict,
        away_stats: Dict,
        h2h: Dict,
        match_context: Dict,
    ) -> Dict[str, float]:
        """
        Build the full feature vector for a single match.
        
        Args:
            home_stats: Home team aggregated statistics
            away_stats: Away team aggregated statistics
            h2h: Head-to-head record between the two teams
            match_context: Tournament stage, venue, etc.
        
        Returns:
            Dictionary of feature_name -> value
        """
        features = {}

        # ── 1. Rating Features ──
        features["home_elo"] = home_stats.get("elo_rating", 1500)
        features["away_elo"] = away_stats.get("elo_rating", 1500)
        features["elo_diff"] = features["home_elo"] - features["away_elo"]
        features["elo_ratio"] = features["home_elo"] / max(features["away_elo"], 1)

        features["home_fifa_rank"] = home_stats.get("fifa_ranking", 50)
        features["away_fifa_rank"] = away_stats.get("fifa_ranking", 50)
        features["rank_diff"] = features["away_fifa_rank"] - features["home_fifa_rank"]  # Lower is better

        # ── 2. Form Features (Last 5) ──
        features["home_form_points"] = home_stats.get("form_points_5", 0.5)
        features["away_form_points"] = away_stats.get("form_points_5", 0.5)
        features["form_diff"] = features["home_form_points"] - features["away_form_points"]

        features["home_wins_5"] = home_stats.get("wins_last_5", 0)
        features["away_wins_5"] = away_stats.get("wins_last_5", 0)
        features["home_losses_5"] = home_stats.get("losses_last_5", 0)
        features["away_losses_5"] = away_stats.get("losses_last_5", 0)

        # ── 3. Goal Features ──
        features["home_goals_scored_avg"] = home_stats.get("goals_scored_avg_5", 1.0)
        features["away_goals_scored_avg"] = away_stats.get("goals_scored_avg_5", 1.0)
        features["home_goals_conceded_avg"] = home_stats.get("goals_conceded_avg_5", 1.0)
        features["away_goals_conceded_avg"] = away_stats.get("goals_conceded_avg_5", 1.0)

        features["home_goal_diff_avg"] = (
            features["home_goals_scored_avg"] - features["home_goals_conceded_avg"]
        )
        features["away_goal_diff_avg"] = (
            features["away_goals_scored_avg"] - features["away_goals_conceded_avg"]
        )

        # Expected total goals
        features["expected_total_goals"] = (
            features["home_goals_scored_avg"]
            + features["away_goals_scored_avg"]
        ) / 2 + (
            features["home_goals_conceded_avg"]
            + features["away_goals_conceded_avg"]
        ) / 2

        # ── 4. xG Features ──
        features["home_xg_avg"] = home_stats.get("xg_avg_5", features["home_goals_scored_avg"])
        features["away_xg_avg"] = away_stats.get("xg_avg_5", features["away_goals_scored_avg"])
        features["home_xga_avg"] = home_stats.get("xga_avg_5", features["home_goals_conceded_avg"])
        features["away_xga_avg"] = away_stats.get("xga_avg_5", features["away_goals_conceded_avg"])

        # xG overperformance (goals scored - xG: positive = overperforming)
        features["home_xg_overperformance"] = (
            features["home_goals_scored_avg"] - features["home_xg_avg"]
        )
        features["away_xg_overperformance"] = (
            features["away_goals_scored_avg"] - features["away_xg_avg"]
        )

        # ── 5. Clean Sheet / BTTS Features ──
        features["home_clean_sheets_5"] = home_stats.get("clean_sheets_5", 0)
        features["away_clean_sheets_5"] = away_stats.get("clean_sheets_5", 0)
        features["home_btts_rate"] = home_stats.get("btts_rate_5", 0.5)
        features["away_btts_rate"] = away_stats.get("btts_rate_5", 0.5)
        features["combined_btts_rate"] = (
            features["home_btts_rate"] + features["away_btts_rate"]
        ) / 2

        # ── 6. Home/Away Performance ──
        features["home_team_home_win_rate"] = home_stats.get("home_win_rate", 0.5)
        features["away_team_away_win_rate"] = away_stats.get("away_win_rate", 0.3)
        features["home_advantage_factor"] = (
            features["home_team_home_win_rate"] - features["away_team_away_win_rate"]
        )

        # ── 7. Squad Strength ──
        home_value = home_stats.get("squad_market_value", 500)
        away_value = away_stats.get("squad_market_value", 500)
        features["home_squad_value"] = home_value
        features["away_squad_value"] = away_value
        features["squad_value_ratio"] = home_value / max(away_value, 1)

        features["home_avg_age"] = home_stats.get("avg_squad_age", 27)
        features["away_avg_age"] = away_stats.get("avg_squad_age", 27)

        # ── 8. Injuries & Suspensions ──
        features["home_injured"] = home_stats.get("injured_players_count", 0)
        features["away_injured"] = away_stats.get("injured_players_count", 0)
        features["home_suspended"] = home_stats.get("suspended_players_count", 0)
        features["away_suspended"] = away_stats.get("suspended_players_count", 0)
        features["home_unavailable"] = features["home_injured"] + features["home_suspended"]
        features["away_unavailable"] = features["away_injured"] + features["away_suspended"]

        # ── 9. Head-to-Head ──
        features["h2h_total_matches"] = h2h.get("total_matches", 0)
        features["h2h_home_wins"] = h2h.get("home_wins", 0)
        features["h2h_away_wins"] = h2h.get("away_wins", 0)
        features["h2h_draws"] = h2h.get("draws", 0)

        if features["h2h_total_matches"] > 0:
            features["h2h_home_win_rate"] = (
                features["h2h_home_wins"] / features["h2h_total_matches"]
            )
            features["h2h_draw_rate"] = (
                features["h2h_draws"] / features["h2h_total_matches"]
            )
        else:
            features["h2h_home_win_rate"] = 0.4
            features["h2h_draw_rate"] = 0.25

        # ── 10. Tournament Context ──
        stage = match_context.get("stage", "group")
        tournament_type = match_context.get("tournament_type", "friendly")

        features["stage_weight"] = self.STAGE_WEIGHTS.get(stage, 1.0)
        features["tournament_weight"] = self.TOURNAMENT_TYPE_WEIGHTS.get(tournament_type, 1.0)
        features["match_importance"] = features["stage_weight"] * features["tournament_weight"]

        # Is knockout (no draw allowed effectively — more decisive play)
        features["is_knockout"] = 1.0 if stage in (
            "round_of_16", "quarter_final", "semi_final", "final"
        ) else 0.0

        # ── 10. Last match features (goals in last 10 games) ──
        features["home_goals_scored_avg_10"] = home_stats.get("goals_scored_avg_10", features["home_goals_scored_avg"])
        features["away_goals_scored_avg_10"] = away_stats.get("goals_scored_avg_10", features["away_goals_scored_avg"])
        features["home_goals_conceded_avg_10"] = home_stats.get("goals_conceded_avg_10", features["home_goals_conceded_avg"])
        features["away_goals_conceded_avg_10"] = away_stats.get("goals_conceded_avg_10", features["away_goals_conceded_avg"])

        return features

    def get_feature_names(self) -> List[str]:
        """Return ordered list of feature names used by the ML models."""
        dummy = self.build_match_features(
            home_stats={}, away_stats={}, h2h={}, match_context={}
        )
        return list(dummy.keys())

    def features_to_array(self, features: Dict[str, float]) -> np.ndarray:
        """Convert feature dict to ordered numpy array for model input."""
        names = self.get_feature_names()
        return np.array([features.get(n, 0.0) for n in names], dtype=np.float32)

    @staticmethod
    def calculate_elo_change(
        rating_a: float,
        rating_b: float,
        result: float,  # 1.0 = A wins, 0.5 = draw, 0.0 = A loses
        k: float = 40.0,
        match_weight: float = 1.0,
    ) -> Tuple[float, float]:
        """
        Calculate new Elo ratings after a match.
        Uses FIFA-style weighted K-factor.
        """
        expected_a = 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400))
        expected_b = 1.0 - expected_a

        k_weighted = k * match_weight

        new_a = rating_a + k_weighted * (result - expected_a)
        new_b = rating_b + k_weighted * ((1 - result) - expected_b)

        return new_a, new_b

    @staticmethod
    def implied_probability_from_odds(odds: float) -> float:
        """Convert decimal odds to implied probability."""
        if odds and odds > 0:
            return 1.0 / odds
        return 0.0

    @staticmethod
    def calculate_value_edge(model_prob: float, odds: float) -> float:
        """
        Calculate value edge: model probability - bookmaker implied probability.
        Positive = value bet opportunity.
        """
        implied = FeatureEngineer.implied_probability_from_odds(odds)
        return model_prob - implied
