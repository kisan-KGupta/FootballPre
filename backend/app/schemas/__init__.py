"""
Pydantic Schemas — Request/Response validation
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, date
from enum import Enum


# ── Enums ──

class MatchStatusEnum(str, Enum):
    SCHEDULED = "scheduled"
    LIVE = "live"
    FINISHED = "finished"
    POSTPONED = "postponed"
    CANCELLED = "cancelled"


# ── Team Schemas ──

class TeamBase(BaseModel):
    name: str
    code: Optional[str] = None
    logo_url: Optional[str] = None
    confederation: Optional[str] = None
    fifa_ranking: Optional[int] = None
    elo_rating: float = 1500.0


class TeamResponse(TeamBase):
    id: int
    avg_goals_scored: float = 0.0
    avg_goals_conceded: float = 0.0
    avg_xg: float = 0.0
    avg_xga: float = 0.0
    win_rate_last_10: float = 0.0
    form_string: str = ""
    squad_market_value: Optional[float] = None
    avg_squad_age: Optional[float] = None

    class Config:
        from_attributes = True


class TeamBrief(BaseModel):
    id: int
    name: str
    code: Optional[str] = None
    logo_url: Optional[str] = None
    fifa_ranking: Optional[int] = None
    elo_rating: float = 1500.0
    form_string: str = ""

    class Config:
        from_attributes = True


# ── Tournament Schemas ──

class TournamentResponse(BaseModel):
    id: int
    name: str
    season: Optional[str] = None
    tournament_type: str
    country: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None

    class Config:
        from_attributes = True


# ── Prediction Schemas ──

class PredictionResponse(BaseModel):
    id: int
    match_id: int

    # Winner
    prob_home: float = Field(..., ge=0, le=1)
    prob_draw: float = Field(..., ge=0, le=1)
    prob_away: float = Field(..., ge=0, le=1)
    predicted_outcome: str

    # Over/Under
    prob_over_25: Optional[float] = Field(None, ge=0, le=1)
    prob_under_25: Optional[float] = Field(None, ge=0, le=1)
    predicted_ou: Optional[str] = None

    # BTTS
    prob_btts_yes: Optional[float] = Field(None, ge=0, le=1)
    prob_btts_no: Optional[float] = Field(None, ge=0, le=1)
    predicted_btts: Optional[str] = None

    # Confidence
    confidence_score: float = Field(..., ge=0, le=100)
    risk_level: str
    model_version: Optional[str] = None

    # Value
    value_home: Optional[float] = None
    value_draw: Optional[float] = None
    value_away: Optional[float] = None

    created_at: datetime

    class Config:
        from_attributes = True


class PredictionRequest(BaseModel):
    match_id: int


# ── Match Schemas ──

class MatchOdds(BaseModel):
    odds_home: Optional[float] = None
    odds_draw: Optional[float] = None
    odds_away: Optional[float] = None
    odds_over_25: Optional[float] = None
    odds_under_25: Optional[float] = None
    odds_btts_yes: Optional[float] = None
    odds_btts_no: Optional[float] = None


class MatchStats(BaseModel):
    home_xg: Optional[float] = None
    away_xg: Optional[float] = None
    home_possession: Optional[float] = None
    away_possession: Optional[float] = None
    home_shots: Optional[int] = None
    away_shots: Optional[int] = None
    home_shots_on_target: Optional[int] = None
    away_shots_on_target: Optional[int] = None
    home_corners: Optional[int] = None
    away_corners: Optional[int] = None


class MatchResponse(BaseModel):
    id: int
    api_id: Optional[int] = None
    home_team: TeamBrief
    away_team: TeamBrief
    tournament: Optional[TournamentResponse] = None
    stage: Optional[str] = None
    group_name: Optional[str] = None
    match_date: datetime
    venue: Optional[str] = None
    city: Optional[str] = None
    status: str
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    home_score_ht: Optional[int] = None
    away_score_ht: Optional[int] = None
    odds: MatchOdds
    stats: MatchStats
    predictions: List[PredictionResponse] = []

    class Config:
        from_attributes = True


class MatchListResponse(BaseModel):
    matches: List[MatchResponse]
    total: int
    page: int
    per_page: int


# ── Analytics Schemas ──

class HeadToHeadRecord(BaseModel):
    total_matches: int
    team_a_wins: int
    team_b_wins: int
    draws: int
    team_a_goals: int
    team_b_goals: int
    last_5_results: List[dict]


class TeamFormEntry(BaseModel):
    match_date: datetime
    opponent: str
    result: str  # "W", "D", "L"
    score: str
    goals_scored: int
    goals_conceded: int
    xg: Optional[float] = None
    tournament: Optional[str] = None


class TeamAnalytics(BaseModel):
    team: TeamResponse
    form: List[TeamFormEntry]
    goals_scored_trend: List[float]
    goals_conceded_trend: List[float]
    xg_trend: List[float]


class OddsComparison(BaseModel):
    market: str
    bookmaker_implied_prob: float
    model_prob: float
    value_edge: float  # model_prob - bookmaker_implied_prob
    is_value_bet: bool


class MatchAnalytics(BaseModel):
    match: MatchResponse
    head_to_head: HeadToHeadRecord
    home_form: List[TeamFormEntry]
    away_form: List[TeamFormEntry]
    odds_comparison: List[OddsComparison]
