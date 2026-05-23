# FootPred AI — Football Prediction Platform

FootPred AI is a premium, AI-powered football match prediction platform. It leverages machine learning (XGBoost/LightGBM) to analyze historical match data, current team form, and head-to-head statistics to predict match outcomes, over/under 2.5 goals, and "both teams to score" probabilities.

## 🚀 Features

- **Match Winner Predictions**: AI-generated probabilities for Home Win, Draw, and Away Win.
- **Goal Market Predictions**: Probabilities for Over/Under 2.5 goals and Both Teams to Score (BTTS).
- **Upcoming Predictions Calendar**: Select future dates to automatically view upcoming fixtures and their AI-generated predictions.
- **League Standings**: Live-calculated league tables tracking points, goal difference, and recent form.
- **Team Statistics**: In-depth analysis of team performance over their last 5 and 10 matches.
- **Premium UI**: A sleek, dark-themed dashboard featuring glassmorphism, fluid animations, and Google Fonts typography.

## 🛠️ Technology Stack

- **Backend**: FastAPI (Python)
- **Machine Learning**: Scikit-Learn, XGBoost, LightGBM
- **Data Processing**: Pandas, NumPy
- **Database**: PostgreSQL / SQLite / In-Memory Data Loader (via CSV)
- **Frontend**: Vanilla HTML/CSS/JavaScript with responsive layout
- **Containerization**: Docker & Docker Compose

## 📦 Installation & Setup

### Prerequisites
- Python 3.9+
- Docker (optional, for full stack deployment)

### 1. Local Setup (Without Docker)

Clone the repository and install the dependencies:
```bash
git clone https://github.com/kisan-KGupta/FootballPre.git
cd FootballPre/backend
pip install -r requirements.txt
```

Run the application natively using Uvicorn:
```bash
python -m uvicorn app.main:app --port 8000 --reload
```
The application and the prediction dashboard will be available at: **http://localhost:8000**

### 2. Docker Setup

To spin up the entire stack including the PostgreSQL database and Redis cache:

```bash
docker-compose up --build
```

## 🧠 Machine Learning Model

The platform utilizes a combination of algorithms to formulate its predictions:
- **Feature Engineering**: Calculates ELO ratings, recent form, average goals scored/conceded, and H2H statistics.
- **Calibrated Classifiers**: Employs `CalibratedClassifierCV` over XGBoost and LightGBM models to ensure prediction probabilities are mathematically sound.
- **Risk Assessment**: Calculates an entropy-based confidence score to evaluate the unpredictability of a specific matchup.

## 📁 Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── ml/             # Feature engineering and ML models
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── schemas/        # Pydantic validation schemas
│   │   ├── services/       # Core business logic (prediction orchestrator)
│   │   ├── main.py         # FastAPI application entry point
│   │   └── data_loader.py  # In-memory CSV data processor
│   ├── requirements.txt    # Python dependencies
│   └── Dockerfile          # Backend Docker config
├── frontend/
│   ├── css/                # Styling (Glassmorphism UI)
│   ├── js/                 # Dashboard logic and API integration
│   └── index.html          # Main application UI
├── football_matches_2024_2025.csv  # Core dataset
└── docker-compose.yml      # Orchestration config
```

## 🤝 Contributing
Contributions, issues, and feature requests are welcome! Feel free to check the issues page.
