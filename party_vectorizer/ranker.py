from pathlib import Path
from typing import Self

import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, SplineTransformer

from core.context import GameContext
from core.io import load_model, save_model
from core.paths import FilePaths
from core.types import FloatArray, FloatMatrix, FloatVector
from persistence import JsonlDB, PartyDB

from .fitness import UNSCALED_CATEGORIES, party_to_category_vector


class Ranker(BaseEstimator, RegressorMixin):
    def __init__(self, weights: FloatVector, preprocessor: Pipeline | None = None) -> None:
        self.weights = np.asarray(weights, dtype=np.float64)
        self.preprocessor = preprocessor

    def fit(self, X, y=None) -> Self:
        return self

    def predict(self, X: FloatArray) -> float | FloatVector:
        X_arr = np.asarray(X)
        features = X_arr
        if self.preprocessor is not None and X_arr.shape[-1] != len(self.weights):
            features = self.preprocessor.transform(np.atleast_2d(X_arr))

        if features.ndim == 1:
            return float(np.dot(self.weights, features))

        scores = np.dot(features, self.weights)
        if X_arr.ndim == 1 and scores.size == 1:
            return float(scores.item())
        return scores

    def save(self, path: Path | str = FilePaths.RANKER_MODEL.value) -> Path:
        return save_model(self, path)

    @classmethod
    def load(cls, path: Path | str = FilePaths.RANKER_MODEL.value) -> Self:
        return load_model(path)


def team_features_pipeline() -> Pipeline:
    scaler_step = ColumnTransformer(
        transformers=[("scale_unbouded", MinMaxScaler(), UNSCALED_CATEGORIES)],
        remainder="passthrough",
    )
    steps = [
        ("scaler", scaler_step),
        ("splines", SplineTransformer(degree=1, n_knots=2, extrapolation="continue")),
    ]
    return Pipeline(steps)


def parse_data_from_db(
    db: PartyDB, game_context: GameContext
) -> tuple[FloatMatrix, FloatMatrix]:
    mapper = game_context.mapper
    reqs = db.load_unique_records()

    teams_h, teams_l = [], []

    for request in reqs:
        if request.better not in (1, 2):
            continue

        vec_1 = party_to_category_vector(
            mapper.to_party_domain(request.party_1), game_context.dvec
        )
        vec_2 = party_to_category_vector(
            mapper.to_party_domain(request.party_2), game_context.dvec
        )
        if request.better == 1:
            teams_h.append(vec_1)
            teams_l.append(vec_2)
        elif request.better == 2:
            teams_h.append(vec_2)
            teams_l.append(vec_1)

    if not teams_h:
        raise ValueError(
            "No labeled comparison records found. Records must have 'better' equal to 1 or 2."
        )

    teams_h_np = np.vstack(teams_h)
    teams_l_np = np.vstack(teams_l)
    return teams_h_np, teams_l_np


def create_diff_vectors(
    teams_h: FloatMatrix, teams_l: FloatMatrix
) -> tuple[FloatMatrix, FloatVector]:
    if len(teams_h) != len(teams_l):
        raise ValueError("teams_h and teams_l must have identical lengths.")
    if len(teams_h) == 0:
        raise ValueError("Input teams arrays cannot be empty.")

    diff_pos = teams_h - teams_l
    diff_neg = teams_l - teams_h
    X = np.vstack([diff_pos, diff_neg])
    Y = np.concatenate([np.ones(len(diff_pos)), np.zeros(len(diff_neg))])
    return X, Y


def predict_team_score(
    model: Ranker,
    team_catv: FloatVector,
) -> float:
    return float(model.predict(team_catv))


def run_training_pipeline(
    game_ctx: GameContext,
    export_model: bool = True,
    model_path: Path | str = FilePaths.RANKER_MODEL.value,
) -> Ranker:
    print("=" * 70)
    print("DARKEST GENERATOR - ML RANKING MODEL TRAINING")
    print("=" * 70)

    db = JsonlDB(game_ctx.catalog)
    model_conf = game_ctx.model_conf()

    teams_h, teams_l = parse_data_from_db(db, game_ctx)
    print(f"Loaded {len(teams_h)} labeled pairwise comparisons from JSONL.")

    # 1. Train/Test split on the original paired comparisons
    h_train, h_test, l_train, l_test = train_test_split(
        teams_h, teams_l, test_size=model_conf.test_split, random_state=42
    )

    # 2. Fit preprocessor strictly on training team vectors
    train_teams = np.vstack([h_train, l_train])
    feature_pipeline = team_features_pipeline()
    feature_pipeline.fit(train_teams)

    h_train_trans = feature_pipeline.transform(h_train)
    l_train_trans = feature_pipeline.transform(l_train)
    h_test_trans = feature_pipeline.transform(h_test)
    l_test_trans = feature_pipeline.transform(l_test)

    # 3. Build pairwise difference vectors
    X_train, Y_train = create_diff_vectors(h_train_trans, l_train_trans)
    X_test, Y_test = create_diff_vectors(h_test_trans, l_test_trans)
    print(
        f"Train shape: X={X_train.shape}, Test shape: X={X_test.shape} (augmented symmetric pairs)"
    )

    # 4. Train logistic regression model with sklearn's built-in L-BFGS solver
    model = LogisticRegression(
        C=model_conf.c_regularization,
        fit_intercept=False,
        max_iter=model_conf.max_iterations,
    )
    model.fit(X_train, Y_train)

    # 5. Create integrated Ranker scoring model
    scoring_model = Ranker(model.coef_[0], preprocessor=feature_pipeline)

    # 6. Predict & compute metrics on test set
    Y_pred = model.predict(X_test)
    Y_prob = model.predict_proba(X_test)[:, 1]

    acc = accuracy_score(Y_test, Y_pred)
    prec = precision_score(Y_test, Y_pred, zero_division=0)
    rec = recall_score(Y_test, Y_pred, zero_division=0)
    f1 = f1_score(Y_test, Y_pred, zero_division=0)
    bce = log_loss(Y_test, Y_prob)

    try:
        auc = roc_auc_score(Y_test, Y_prob)
    except ValueError:
        auc = float("nan")

    scores_h = np.array([scoring_model.predict(vec) for vec in h_test])
    scores_l = np.array([scoring_model.predict(vec) for vec in l_test])
    pairwise_acc = np.mean(scores_h > scores_l)

    print("\n" + "-" * 70)
    print("MODEL PERFORMANCE METRICS (Test Set - Held Out)")
    print("-" * 70)
    print(f"  Classification Accuracy : {acc * 100:.2f}%")
    print(
        f"  Pairwise Ranking Accuracy: {pairwise_acc * 100:.2f}% (Winner Score > Loser Score)"
    )
    print(f"  Precision               : {prec:.4f}")
    print(f"  Recall                  : {rec:.4f}")
    print(f"  F1-Score                : {f1:.4f}")
    print(f"  ROC AUC                 : {auc:.4f}")
    print(f"  Binary Cross-Entropy    : {bce:.4f}")

    print("\nConfusion Matrix:")
    print(confusion_matrix(Y_test, Y_pred))

    print("\nClassification Report:")
    print(
        classification_report(
            Y_test, Y_pred, target_names=["Worse (0)", "Better (1)"], zero_division=0
        )
    )

    print("-" * 70)
    print("TOP LEARNED FEATURE WEIGHT COEFFICIENTS")
    print("-" * 70)
    coefs = model.coef_[0]
    top_pos_idx = np.argsort(coefs)[::-1][:5]
    top_neg_idx = np.argsort(coefs)[:5]

    print("Top Positive Weights:")
    for idx in top_pos_idx:
        print(f"  Feature index {idx:2d} : {coefs[idx]:+.4f}")
    print("Top Negative Weights:")
    for idx in top_neg_idx:
        print(f"  Feature index {idx:2d} : {coefs[idx]:+.4f}")
    print("=" * 70)

    if export_model:
        saved_model_path = scoring_model.save(model_path)
        print(f"Ranker model serialized and exported to: {saved_model_path}")

    return scoring_model
