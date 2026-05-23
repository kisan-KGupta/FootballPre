"""
ML Models — XGBoost & LightGBM prediction models.
Three separate models: match winner, over/under 2.5, BTTS.
"""

import os
import numpy as np
from typing import Dict, Optional
import joblib
import xgboost as xgb
import lightgbm as lgb
from sklearn.model_selection import cross_val_score, StratifiedKFold
from sklearn.metrics import accuracy_score
from sklearn.calibration import CalibratedClassifierCV
from app.config import settings


class FootballPredictor:
    """Ensemble of calibrated ML models for football match prediction."""

    MODEL_VERSION = "v1.0.0"

    def __init__(self, model_dir: Optional[str] = None):
        self.model_dir = model_dir or settings.MODEL_DIR
        os.makedirs(self.model_dir, exist_ok=True)
        self.models = {"match_winner": None, "over_under": None, "btts": None}
        self.calibrators = {"match_winner": None, "over_under": None, "btts": None}
        self._load_models()

    def _load_models(self):
        for name in self.models:
            mp = os.path.join(self.model_dir, f"{name}_model.joblib")
            cp = os.path.join(self.model_dir, f"{name}_calibrator.joblib")
            if os.path.exists(mp):
                self.models[name] = joblib.load(mp)
            if os.path.exists(cp):
                self.calibrators[name] = joblib.load(cp)

    def _save_model(self, name: str):
        if self.models[name]:
            joblib.dump(self.models[name], os.path.join(self.model_dir, f"{name}_model.joblib"))
        if self.calibrators[name]:
            joblib.dump(self.calibrators[name], os.path.join(self.model_dir, f"{name}_calibrator.joblib"))

    def train_match_winner(self, X: np.ndarray, y: np.ndarray, sample_weights=None) -> Dict:
        model = xgb.XGBClassifier(
            n_estimators=500, max_depth=6, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, min_child_weight=5,
            reg_alpha=0.1, reg_lambda=1.0, objective="multi:softprob",
            num_class=3, eval_metric="mlogloss", random_state=42,
            use_label_encoder=False,
        )
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        fit_kw = {"sample_weight": sample_weights} if sample_weights is not None else {}
        cv_scores = cross_val_score(model, X, y, cv=cv, scoring="neg_log_loss", fit_params=fit_kw)
        model.fit(X, y, **fit_kw)
        cal = CalibratedClassifierCV(model, cv=3, method="isotonic")
        cal.fit(X, y)
        self.models["match_winner"] = model
        self.calibrators["match_winner"] = cal
        self._save_model("match_winner")
        return {"cv_log_loss": -cv_scores.mean(), "train_acc": accuracy_score(y, model.predict(X))}

    def train_over_under(self, X: np.ndarray, y: np.ndarray, sample_weights=None) -> Dict:
        model = lgb.LGBMClassifier(
            n_estimators=400, max_depth=5, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, min_child_samples=10,
            reg_alpha=0.1, reg_lambda=1.0, random_state=42, verbose=-1,
        )
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        fit_kw = {"sample_weight": sample_weights} if sample_weights is not None else {}
        cv_scores = cross_val_score(model, X, y, cv=cv, scoring="neg_log_loss", fit_params=fit_kw)
        model.fit(X, y, **fit_kw)
        cal = CalibratedClassifierCV(model, cv=3, method="sigmoid")
        cal.fit(X, y)
        self.models["over_under"] = model
        self.calibrators["over_under"] = cal
        self._save_model("over_under")
        return {"cv_log_loss": -cv_scores.mean(), "train_acc": accuracy_score(y, model.predict(X))}

    def train_btts(self, X: np.ndarray, y: np.ndarray, sample_weights=None) -> Dict:
        model = xgb.XGBClassifier(
            n_estimators=400, max_depth=5, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, min_child_weight=5,
            reg_alpha=0.1, reg_lambda=1.0, objective="binary:logistic",
            eval_metric="logloss", random_state=42, use_label_encoder=False,
        )
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        fit_kw = {"sample_weight": sample_weights} if sample_weights is not None else {}
        cv_scores = cross_val_score(model, X, y, cv=cv, scoring="neg_log_loss", fit_params=fit_kw)
        model.fit(X, y, **fit_kw)
        cal = CalibratedClassifierCV(model, cv=3, method="isotonic")
        cal.fit(X, y)
        self.models["btts"] = model
        self.calibrators["btts"] = cal
        self._save_model("btts")
        return {"cv_log_loss": -cv_scores.mean(), "train_acc": accuracy_score(y, model.predict(X))}

    def predict_match(self, features: np.ndarray) -> Dict:
        if features.ndim == 1:
            features = features.reshape(1, -1)
        result = {}

        # Match Winner
        if self.calibrators["match_winner"]:
            probs = self.calibrators["match_winner"].predict_proba(features)[0]
        elif self.models["match_winner"]:
            probs = self.models["match_winner"].predict_proba(features)[0]
        else:
            probs = self._fallback_winner(features)
        result["prob_home"] = float(probs[0])
        result["prob_draw"] = float(probs[1])
        result["prob_away"] = float(probs[2])
        result["predicted_outcome"] = ["home", "draw", "away"][np.argmax(probs)]

        # Over/Under
        if self.calibrators["over_under"]:
            ou = self.calibrators["over_under"].predict_proba(features)[0]
        elif self.models["over_under"]:
            ou = self.models["over_under"].predict_proba(features)[0]
        else:
            ou = self._fallback_ou(features)
        result["prob_under_25"] = float(ou[0])
        result["prob_over_25"] = float(ou[1])
        result["predicted_ou"] = "over" if ou[1] > 0.5 else "under"

        # BTTS
        if self.calibrators["btts"]:
            bt = self.calibrators["btts"].predict_proba(features)[0]
        elif self.models["btts"]:
            bt = self.models["btts"].predict_proba(features)[0]
        else:
            bt = self._fallback_btts(features)
        result["prob_btts_no"] = float(bt[0])
        result["prob_btts_yes"] = float(bt[1])
        result["predicted_btts"] = "yes" if bt[1] > 0.5 else "no"

        # Confidence
        result["confidence_score"] = self._calc_confidence(probs, ou, bt)
        result["risk_level"] = "low" if result["confidence_score"] >= 70 else "medium" if result["confidence_score"] >= 45 else "high"
        result["model_version"] = self.MODEL_VERSION
        return result

    def _calc_confidence(self, wp, ou, bt) -> float:
        max_p = np.max(wp)
        entropy = -np.sum(wp * np.log(wp + 1e-10))
        dec = 1.0 - (entropy / np.log(3))
        ou_c = abs(ou[1] - 0.5) * 2
        bt_c = abs(bt[1] - 0.5) * 2
        conf = 0.5 * (max_p * dec * 100) + 0.25 * (ou_c * 100) + 0.25 * (bt_c * 100)
        if not any(m is not None for m in self.models.values()):
            conf *= 0.6
        return min(max(conf, 5.0), 95.0)

    @staticmethod
    def _fallback_winner(f):
        f = f[0] if f.ndim == 2 else f
        elo_diff = float(f[2]) if len(f) > 2 else 0
        home_exp = 1.0 / (1.0 + 10 ** (-elo_diff / 400))
        draw = max(0.10, min(0.35, 0.25 * (1 - abs(elo_diff) / 800)))
        rem = 1.0 - draw
        return np.array([rem * home_exp, draw, rem * (1 - home_exp)])

    @staticmethod
    def _fallback_ou(f):
        f = f[0] if f.ndim == 2 else f
        eg = float(f[17]) if len(f) > 17 else 2.5
        over = 1.0 / (1.0 + np.exp(-(eg - 2.5) * 2))
        return np.array([1 - over, over])

    @staticmethod
    def _fallback_btts(f):
        f = f[0] if f.ndim == 2 else f
        rate = float(f[27]) if len(f) > 27 else 0.5
        return np.array([1 - rate, rate])
