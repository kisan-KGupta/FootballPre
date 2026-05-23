"""
SQLAlchemy Models — Team, Match, Tournament, Prediction
"""

from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Date, Boolean,
    ForeignKey, Text, JSON, Enum as SAEnum, UniqueConstraint
)
from sqlalchemy.orm import relationship
import enum
from app.database import Base


# ── Enums ──

class MatchStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    FINISHED = "finished"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"


class TournamentType(str, enum.Enum):
    WORLD_CUP = "world_cup"
    CONTINENTAL = "continental"
    NATIONS_LEAGUE = "nations_league"
    FRIENDLY = "friendly"
    QUALIFIER = "qualifier"


class TournamentStage(str, enum.Enum):
    GROUP = "group"
    ROUND_OF_16 = "round_of_16"
    QUARTER_FINAL = "quarter_final"
    SEMI_FINAL = "semi_final"
    THIRD_PLACE = "third_place"
    FINAL = "final"
    QUALIFIER = "qualifier"


# ── Team ──

class Team(Base):
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    code = Column(String(10), unique=True)  # e.g. "BRA", "GER"
    logo_url = Column(String(500))
    confederation = Column(String(20))  # UEFA, CONMEBOL, etc.
    fifa_ranking = Column(Integer)
    elo_rating = Column(Float, default=1500.0)

    # ── Computed stats (updated periodically) ──
    avg_goals_scored = Column(Float, default=0.0)
    avg_goals_conceded = Column(Float, default=0.0)
    avg_xg = Column(Float, default=0.0)
    avg_xga = Column(Float, default=0.0)
    win_rate_last_10 = Column(Float, default=0.0)
    form_string = Column(String(20), default="")  # e.g. "WWDLW"

    # ── Squad info ──
    squad_market_value = Column(Float)  # in millions EUR
    avg_squad_age = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    home_matches = relationship("Match", foreign_keys="Match.home_team_id", back_populates="home_team")
    away_matches = relationship("Match", foreign_keys="Match.away_team_id", back_populates="away_team")

    def __repr__(self):
        return f"<Team {self.name} (ELO: {self.elo_rating})>"


# ── Tournament ──

class Tournament(Base):
    __tablename__ = "tournaments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    season = Column(String(20))
    tournament_type = Column(SAEnum(TournamentType), nullable=False)
    country = Column(String(100))  # Host country
    start_date = Column(Date)
    end_date = Column(Date)
    api_id = Column(Integer, unique=True)  # API-Football league ID

    created_at = Column(DateTime, default=datetime.utcnow)

    matches = relationship("Match", back_populates="tournament")

    def __repr__(self):
        return f"<Tournament {self.name} ({self.season})>"


# ── Match ──

class Match(Base):
    __tablename__ = "matches"
    __table_args__ = (
        UniqueConstraint("api_id", name="uq_match_api_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    api_id = Column(Integer, index=True)  # API-Football fixture ID

    # Teams
    home_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    away_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)

    # Tournament info
    tournament_id = Column(Integer, ForeignKey("tournaments.id"))
    stage = Column(SAEnum(TournamentStage))
    group_name = Column(String(20))  # e.g. "Group A"

    # Schedule
    match_date = Column(DateTime, nullable=False, index=True)
    venue = Column(String(200))
    city = Column(String(100))

    # Result
    status = Column(SAEnum(MatchStatus), default=MatchStatus.SCHEDULED)
    home_score = Column(Integer)
    away_score = Column(Integer)
    home_score_ht = Column(Integer)  # Half-time
    away_score_ht = Column(Integer)

    # Advanced stats (post-match)
    home_xg = Column(Float)
    away_xg = Column(Float)
    home_possession = Column(Float)
    away_possession = Column(Float)
    home_shots = Column(Integer)
    away_shots = Column(Integer)
    home_shots_on_target = Column(Integer)
    away_shots_on_target = Column(Integer)
    home_corners = Column(Integer)
    away_corners = Column(Integer)
    home_fouls = Column(Integer)
    away_fouls = Column(Integer)

    # Pre-match context
    home_elo_pre = Column(Float)  # ELO before match
    away_elo_pre = Column(Float)
    home_fifa_rank_pre = Column(Integer)
    away_fifa_rank_pre = Column(Integer)

    # Odds
    odds_home = Column(Float)
    odds_draw = Column(Float)
    odds_away = Column(Float)
    odds_over_25 = Column(Float)
    odds_under_25 = Column(Float)
    odds_btts_yes = Column(Float)
    odds_btts_no = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    home_team = relationship("Team", foreign_keys=[home_team_id], back_populates="home_matches")
    away_team = relationship("Team", foreign_keys=[away_team_id], back_populates="away_matches")
    tournament = relationship("Tournament", back_populates="matches")
    predictions = relationship("Prediction", back_populates="match")

    def __repr__(self):
        return f"<Match {self.home_team_id} vs {self.away_team_id} ({self.match_date})>"


# ── Prediction ──

class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    match_id = Column(Integer, ForeignKey("matches.id"), nullable=False)

    # Match winner probabilities
    prob_home = Column(Float, nullable=False)
    prob_draw = Column(Float, nullable=False)
    prob_away = Column(Float, nullable=False)
    predicted_outcome = Column(String(10))  # "home", "draw", "away"

    # Over/Under 2.5
    prob_over_25 = Column(Float)
    prob_under_25 = Column(Float)
    predicted_ou = Column(String(10))  # "over", "under"

    # BTTS
    prob_btts_yes = Column(Float)
    prob_btts_no = Column(Float)
    predicted_btts = Column(String(5))  # "yes", "no"

    # Confidence & risk
    confidence_score = Column(Float)  # 0-100
    risk_level = Column(String(10))  # "low", "medium", "high"
    model_version = Column(String(50))

    # Feature snapshot (for auditability)
    features_snapshot = Column(JSON)

    # Value bets (model prob vs bookmaker implied prob)
    value_home = Column(Float)
    value_draw = Column(Float)
    value_away = Column(Float)

    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    match = relationship("Match", back_populates="predictions")

    def __repr__(self):
        return f"<Prediction match={self.match_id} H:{self.prob_home:.0%} D:{self.prob_draw:.0%} A:{self.prob_away:.0%}>"


# ── Team Performance Snapshot ──
# Captures team stats at a specific point in time for training data

class TeamSnapshot(Base):
    __tablename__ = "team_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    match_id = Column(Integer, ForeignKey("matches.id"), nullable=False)
    snapshot_date = Column(Date, nullable=False)

    elo_rating = Column(Float)
    fifa_ranking = Column(Integer)
    form_points = Column(Float)  # Points from last 5 matches (W=3,D=1,L=0) / 15
    goals_scored_avg_5 = Column(Float)
    goals_conceded_avg_5 = Column(Float)
    xg_avg_5 = Column(Float)
    xga_avg_5 = Column(Float)
    clean_sheets_5 = Column(Integer)
    wins_last_5 = Column(Integer)
    draws_last_5 = Column(Integer)
    losses_last_5 = Column(Integer)
    goals_scored_avg_10 = Column(Float)
    goals_conceded_avg_10 = Column(Float)
    home_win_rate = Column(Float)
    away_win_rate = Column(Float)
    squad_market_value = Column(Float)
    avg_squad_age = Column(Float)
    injured_players_count = Column(Integer, default=0)
    suspended_players_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
