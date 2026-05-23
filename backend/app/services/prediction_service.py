"""
Prediction Service — Orchestrates feature engineering + ML prediction.
"""

from typing import Dict, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import desc
from datetime import datetime

from app.ml.models import FootballPredictor
from app.ml.features import FeatureEngineer
from app.models import Match, Team, Prediction, TeamSnapshot, MatchStatus


class PredictionService:
    """High-level service that ties feature engineering to ML models."""

    def __init__(self):
        self.predictor = FootballPredictor()
        self.feature_eng = FeatureEngineer()

    def predict_match(self, db: Session, match_id: int) -> Dict:
        """Generate predictions for a specific match."""
        match = db.query(Match).filter(Match.id == match_id).first()
        if not match:
            raise ValueError(f"Match {match_id} not found")

        home_team = db.query(Team).filter(Team.id == match.home_team_id).first()
        away_team = db.query(Team).filter(Team.id == match.away_team_id).first()

        home_stats = self._get_team_stats(db, home_team, match.id)
        away_stats = self._get_team_stats(db, away_team, match.id)
        h2h = self._get_h2h(db, match.home_team_id, match.away_team_id)

        match_context = {
            "stage": match.stage.value if match.stage else "group",
            "tournament_type": match.tournament.tournament_type.value if match.tournament else "friendly",
        }

        features = self.feature_eng.build_match_features(home_stats, away_stats, h2h, match_context)
        feat_array = self.feature_eng.features_to_array(features)
        prediction = self.predictor.predict_match(feat_array)

        # Calculate value edges if odds exist
        if match.odds_home:
            prediction["value_home"] = FeatureEngineer.calculate_value_edge(prediction["prob_home"], match.odds_home)
            prediction["value_draw"] = FeatureEngineer.calculate_value_edge(prediction["prob_draw"], match.odds_draw)
            prediction["value_away"] = FeatureEngineer.calculate_value_edge(prediction["prob_away"], match.odds_away)

        prediction["features_snapshot"] = features
        prediction["match_id"] = match_id

        # Save prediction
        pred_record = Prediction(
            match_id=match_id,
            prob_home=prediction["prob_home"],
            prob_draw=prediction["prob_draw"],
            prob_away=prediction["prob_away"],
            predicted_outcome=prediction["predicted_outcome"],
            prob_over_25=prediction.get("prob_over_25"),
            prob_under_25=prediction.get("prob_under_25"),
            predicted_ou=prediction.get("predicted_ou"),
            prob_btts_yes=prediction.get("prob_btts_yes"),
            prob_btts_no=prediction.get("prob_btts_no"),
            predicted_btts=prediction.get("predicted_btts"),
            confidence_score=prediction["confidence_score"],
            risk_level=prediction["risk_level"],
            model_version=prediction["model_version"],
            features_snapshot=features,
            value_home=prediction.get("value_home"),
            value_draw=prediction.get("value_draw"),
            value_away=prediction.get("value_away"),
        )
        db.add(pred_record)
        db.commit()
        db.refresh(pred_record)

        prediction["id"] = pred_record.id
        prediction["created_at"] = pred_record.created_at
        return prediction

    def _get_team_stats(self, db: Session, team: Team, match_id: int) -> Dict:
        """Build team stats dict from DB."""
        snapshot = (
            db.query(TeamSnapshot)
            .filter(TeamSnapshot.team_id == team.id, TeamSnapshot.match_id == match_id)
            .first()
        )
        stats = {
            "elo_rating": team.elo_rating or 1500,
            "fifa_ranking": team.fifa_ranking or 50,
            "squad_market_value": team.squad_market_value or 500,
            "avg_squad_age": team.avg_squad_age or 27,
        }
        if snapshot:
            stats.update({
                "form_points_5": snapshot.form_points or 0.5,
                "wins_last_5": snapshot.wins_last_5 or 0,
                "losses_last_5": snapshot.losses_last_5 or 0,
                "goals_scored_avg_5": snapshot.goals_scored_avg_5 or 1.0,
                "goals_conceded_avg_5": snapshot.goals_conceded_avg_5 or 1.0,
                "xg_avg_5": snapshot.xg_avg_5 or stats.get("goals_scored_avg_5", 1.0),
                "xga_avg_5": snapshot.xga_avg_5 or stats.get("goals_conceded_avg_5", 1.0),
                "clean_sheets_5": snapshot.clean_sheets_5 or 0,
                "goals_scored_avg_10": snapshot.goals_scored_avg_10 or 1.0,
                "goals_conceded_avg_10": snapshot.goals_conceded_avg_10 or 1.0,
                "home_win_rate": snapshot.home_win_rate or 0.5,
                "away_win_rate": snapshot.away_win_rate or 0.3,
                "injured_players_count": snapshot.injured_players_count or 0,
                "suspended_players_count": snapshot.suspended_players_count or 0,
            })
        else:
            # Compute from recent matches
            stats.update(self._compute_form_from_matches(db, team.id))
        return stats

    def _compute_form_from_matches(self, db: Session, team_id: int) -> Dict:
        """Compute team form from recent finished matches."""
        recent = (
            db.query(Match)
            .filter(
                Match.status == MatchStatus.FINISHED,
                (Match.home_team_id == team_id) | (Match.away_team_id == team_id),
            )
            .order_by(desc(Match.match_date))
            .limit(10)
            .all()
        )
        if not recent:
            return {
                "form_points_5": 0.5, "wins_last_5": 2, "losses_last_5": 1,
                "goals_scored_avg_5": 1.2, "goals_conceded_avg_5": 1.0,
                "clean_sheets_5": 1, "goals_scored_avg_10": 1.2,
                "goals_conceded_avg_10": 1.0, "home_win_rate": 0.5,
                "away_win_rate": 0.3, "btts_rate_5": 0.5,
            }

        wins5 = draws5 = losses5 = 0
        gs5 = gc5 = cs5 = btts5 = 0
        gs10 = gc10 = 0

        for i, m in enumerate(recent):
            is_home = m.home_team_id == team_id
            scored = (m.home_score or 0) if is_home else (m.away_score or 0)
            conceded = (m.away_score or 0) if is_home else (m.home_score or 0)

            if i < 10:
                gs10 += scored
                gc10 += conceded
            if i < 5:
                gs5 += scored
                gc5 += conceded
                if scored > 0 and conceded > 0:
                    btts5 += 1
                if conceded == 0:
                    cs5 += 1
                if scored > conceded:
                    wins5 += 1
                elif scored == conceded:
                    draws5 += 1
                else:
                    losses5 += 1

        n5 = min(len(recent), 5)
        n10 = min(len(recent), 10)
        form_pts = (wins5 * 3 + draws5) / (n5 * 3) if n5 > 0 else 0.5

        return {
            "form_points_5": form_pts,
            "wins_last_5": wins5,
            "losses_last_5": losses5,
            "goals_scored_avg_5": gs5 / n5 if n5 else 1.0,
            "goals_conceded_avg_5": gc5 / n5 if n5 else 1.0,
            "clean_sheets_5": cs5,
            "goals_scored_avg_10": gs10 / n10 if n10 else 1.0,
            "goals_conceded_avg_10": gc10 / n10 if n10 else 1.0,
            "home_win_rate": 0.5,
            "away_win_rate": 0.3,
            "btts_rate_5": btts5 / n5 if n5 else 0.5,
        }

    def _get_h2h(self, db: Session, team_a_id: int, team_b_id: int) -> Dict:
        """Get head-to-head record between two teams."""
        matches = (
            db.query(Match)
            .filter(
                Match.status == MatchStatus.FINISHED,
                (
                    (Match.home_team_id == team_a_id) & (Match.away_team_id == team_b_id)
                ) | (
                    (Match.home_team_id == team_b_id) & (Match.away_team_id == team_a_id)
                ),
            )
            .order_by(desc(Match.match_date))
            .limit(20)
            .all()
        )

        h2h = {"total_matches": len(matches), "home_wins": 0, "away_wins": 0, "draws": 0}
        for m in matches:
            if m.home_score == m.away_score:
                h2h["draws"] += 1
            elif m.home_team_id == team_a_id:
                if m.home_score > m.away_score:
                    h2h["home_wins"] += 1
                else:
                    h2h["away_wins"] += 1
            else:
                if m.home_score > m.away_score:
                    h2h["away_wins"] += 1
                else:
                    h2h["home_wins"] += 1
        return h2h


# Singleton
prediction_service = PredictionService()
