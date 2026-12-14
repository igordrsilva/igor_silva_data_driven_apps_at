"""Acesso aos dados abertos da StatsBomb (biblioteca statsbombpy)."""
import pickle
from functools import lru_cache
from pathlib import Path

import pandas as pd
from statsbombpy import sb

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
DATA_DIR.mkdir(exist_ok=True)

COPA_DO_MUNDO = 43

COLUNAS_USADAS = [
    "foul_committed_card", "bad_behaviour_card", "shot_key_pass_id", "shot_type", "shot_outcome",
    "shot_statsbomb_xg", "substitution_replacement", "pass_outcome", "duel_type", "position",
]


class MatchNotFound(Exception):
    pass


def extract_competitions_info(competition_id: int | None = COPA_DO_MUNDO) -> pd.DataFrame:
    """Temporadas disponíveis. Se um id for informado, filtra só aquela competição."""
    path = DATA_DIR / "raw_competitions.csv"

    if path.exists():
        competitions = pd.read_csv(path)
    else:
        competitions = pd.DataFrame(sb.competitions())
        competitions.to_csv(path, index=False)

    if competition_id is None:
        return competitions
    return competitions[competitions["competition_id"] == competition_id]


def extract_matches_info(competitions_df: pd.DataFrame) -> pd.DataFrame:
    """Partidas de todas as temporadas do DataFrame de competições."""
    path = DATA_DIR / "raw_matches.csv"

    if path.exists():
        matches = pd.read_csv(path)
    else:
        lista = [
            sb.matches(competition_id=row["competition_id"], season_id=row["season_id"])
            for _, row in competitions_df.iterrows()
        ]
        matches = pd.concat(lista, ignore_index=True)
        matches.to_csv(path, index=False)

    temporadas = competitions_df.set_index("season_id")["season_name"].to_dict()
    matches["season"] = matches["season_id"].map(temporadas)

    colunas = ["match_id", "match_date", "home_team", "away_team", "home_score", "away_score", "season"]
    return matches[colunas].sort_values("match_date").reset_index(drop=True)


@lru_cache(maxsize=8)
def get_raw_match(match_id: int) -> dict:
    """Dados brutos de uma partida: {"events": DataFrame, "lineups": {time: DataFrame}}."""
    path = DATA_DIR / f"match_{match_id}.pkl"

    if path.exists():
        raw = pickle.loads(path.read_bytes())
    else:
        try:
            raw = {"events": sb.events(match_id=match_id), "lineups": sb.lineups(match_id=match_id)}
        except Exception as erro:
            raise MatchNotFound(f"Partida {match_id} não encontrada na base aberta da StatsBomb.") from erro
        path.write_bytes(pickle.dumps(raw))

    for coluna in COLUNAS_USADAS:
        if coluna not in raw["events"].columns:
            raw["events"][coluna] = None
    return raw
