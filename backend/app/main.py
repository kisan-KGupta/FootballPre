"""
Football Prediction Platform — FastAPI Application
Serves both the API and the frontend dashboard.
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from typing import Optional
from pathlib import Path

from app.data_loader import DataLoader
from app.ml.features import FeatureEngineer
from app.ml.models import FootballPredictor

app = FastAPI(
    title="Football Prediction Platform",
    description="AI-Powered Football Match Prediction API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize components
data_loader = DataLoader()
feature_eng = FeatureEngineer()
predictor = FootballPredictor()

# Serve frontend
frontend_dir = Path(__file__).parent.parent.parent / "frontend"


@app.get("/", include_in_schema=False)
async def serve_frontend():
    index = frontend_dir / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return {"message": "Football Prediction Platform API", "docs": "/docs"}


@app.get("/api/v1/leagues")
async def get_leagues():
    """Get all available leagues."""
    return data_loader.get_available_leagues()


@app.get("/api/v1/standings/{league_code}")
async def get_standings(league_code: str):
    """Get league standings."""
    standings = data_loader.league_standings.get(league_code)
    if not standings:
        raise HTTPException(status_code=404, detail=f"League {league_code} not found")
    return standings


@app.get("/api/v1/matches/{league_code}")
async def get_matches(
    league_code: str,
    matchday: Optional[int] = None,
    limit: int = Query(20, ge=1, le=100)
):
    """Get matches for a league, optionally filtered by matchday."""
    matches = data_loader.get_matches_by_league(league_code, matchday)
    return matches[:limit]


@app.get("/api/v1/calendar/dates")
async def get_calendar_dates():
    """Get all unique dates for matches."""
    return data_loader.get_calendar_dates()

@app.get("/api/v1/calendar/matches/{target_date}")
async def get_calendar_matches(target_date: str):
    """Get matches on a specific date with AI predictions."""
    matches = data_loader.get_matches_by_date(target_date)
    # Generate predictions for each match to act as "upcoming predictions"
    for m in matches:
        try:
            home_stats = data_loader.get_team_stats(m['home_team_id'])
            away_stats = data_loader.get_team_stats(m['away_team_id'])
            h2h = data_loader.get_h2h(m['home_team_id'], m['away_team_id'])
            match_context = {"stage": "group", "tournament_type": "continental"}
            features = feature_eng.build_match_features(home_stats, away_stats, h2h, match_context)
            feat_array = feature_eng.features_to_array(features)
            m['prediction'] = predictor.predict_match(feat_array)
        except Exception:
            m['prediction'] = None
    return matches

@app.get("/api/v1/team/{team_id}/form")
async def get_team_form(team_id: int, n: int = Query(10, ge=1, le=20)):
    """Get recent form for a team."""
    form = data_loader.get_team_form(team_id, n)
    team_name = data_loader.teams.get(team_id, "Unknown")
    stats = data_loader.get_team_stats(team_id)
    return {"team_id": team_id, "team_name": team_name, "form": form, "stats": stats}


@app.get("/api/v1/predict/{home_team_id}/{away_team_id}")
async def predict_match(home_team_id: int, away_team_id: int):
    """Generate AI prediction for a match between two teams."""
    home_name = data_loader.teams.get(home_team_id)
    away_name = data_loader.teams.get(away_team_id)
    if not home_name or not away_name:
        raise HTTPException(status_code=404, detail="Team not found")

    home_stats = data_loader.get_team_stats(home_team_id)
    away_stats = data_loader.get_team_stats(away_team_id)
    h2h = data_loader.get_h2h(home_team_id, away_team_id)
    match_context = {"stage": "group", "tournament_type": "continental"}

    features = feature_eng.build_match_features(home_stats, away_stats, h2h, match_context)
    feat_array = feature_eng.features_to_array(features)
    prediction = predictor.predict_match(feat_array)

    home_form = data_loader.get_team_form(home_team_id, 5)
    away_form = data_loader.get_team_form(away_team_id, 5)

    return {
        "home_team": {"id": home_team_id, "name": home_name},
        "away_team": {"id": away_team_id, "name": away_name},
        "prediction": prediction,
        "home_stats": home_stats,
        "away_stats": away_stats,
        "h2h": h2h,
        "home_form": home_form,
        "away_form": away_form,
    }


@app.get("/api/v1/h2h/{team_a_id}/{team_b_id}")
async def get_h2h(team_a_id: int, team_b_id: int):
    """Get head-to-head record between two teams."""
    return {
        "team_a": {"id": team_a_id, "name": data_loader.teams.get(team_a_id, "Unknown")},
        "team_b": {"id": team_b_id, "name": data_loader.teams.get(team_b_id, "Unknown")},
        **data_loader.get_h2h(team_a_id, team_b_id)
    }


@app.get("/api/v1/teams")
async def get_teams(league_code: Optional[str] = None):
    """Get all teams, optionally filtered by league."""
    if league_code:
        lm = data_loader.matches_df[data_loader.matches_df['competition_code'] == league_code]
        team_ids = set(lm['home_team_id'].unique()) | set(lm['away_team_id'].unique())
    else:
        team_ids = data_loader.teams.keys()
    return [{"id": int(tid), "name": data_loader.teams[tid]}
            for tid in sorted(team_ids) if tid in data_loader.teams]


# Mount static files AFTER API routes so they don't shadow them
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")
