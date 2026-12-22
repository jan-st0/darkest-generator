import argparse
from typing import Protocol

import uvicorn

from core.context import GameContext
from party_vectorizer import run_training_pipeline
from persistence import JsonlDB
from team_api import create_team_api


def make_game_ctx() -> GameContext:
    return GameContext()


class StrategyDispatch(Protocol):
    def run(self) -> None: ...


class PsService:
    def run(self) -> None:
        game_ctx = make_game_ctx()
        app = create_team_api(JsonlDB(game_ctx.catalog), game_ctx)
        uvicorn.run(app)


class TrainRankerService:
    def run(self) -> None:
        game_ctx = make_game_ctx()
        run_training_pipeline(game_ctx)


class NoAction:
    def run(self) -> None:
        pass


def build_args() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.set_defaults(handler=NoAction)
    parser.add_argument(
        "-ps",
        "--party-service",
        dest="handler",
        action="store_const",
        const=PsService,
    )
    parser.add_argument(
        "-r",
        "--train-ranker",
        "--ranker",
        dest="handler",
        action="store_const",
        const=TrainRankerService,
        help="Train the party Ranker model and export it to models/ranker.pkl",
    )
    return parser


if __name__ == "__main__":
    parser = build_args()
    args = parser.parse_args()
    args.handler().run()
