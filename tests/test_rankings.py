import numpy as np
import pandas as pd
import pytest

from leioa_stats.metrics import league, rankings
from leioa_stats.metrics.origins import ORIGIN_COLUMNS

STATS = {stat.term: stat for stat in rankings.STATS}
BOX = ["T1M", "T1A", "T2M", "T2A", "T3M", "T3A", "RO", "RD", "AS", "PER", "REC", "TAP",
       "FP", "FR", "VAL"]  # fmt: skip


def _tables(schedule, seed=1):
    """Partidos inventados: `schedule` es una lista de (local, visitante)."""
    rng = np.random.default_rng(seed)
    rows, origins = [], []
    for i, pair in enumerate(schedule):
        for team, opponent in (pair, pair[::-1]):
            row = dict(zip(BOX, (int(v) for v in rng.integers(8, 20, len(BOX))), strict=True))
            for made, attempts in (("T1M", "T1A"), ("T2M", "T2A"), ("T3M", "T3A")):
                row[attempts] += row[made]
            row["PTS"] = row["T1M"] + 2 * row["T2M"] + 3 * row["T3M"]
            key = {"match_id": str(i), "team": team, "opponent": opponent}
            rows.append({**key, "round": i, "home": team == pair[0], "game_minutes": 40, **row})
            origins.append({**key, **dict.fromkeys(ORIGIN_COLUMNS, 5)})
    return pd.DataFrame(rows), pd.DataFrame(origins)


def test_rank_uses_average_not_total():
    teams, origins = _tables([("A", "B"), ("A", "C")])
    teams["RO"] = teams["team"].map({"A": 10, "B": 12, "C": 5})
    teams["RD"] = 20
    table, average = rankings.ranking(rankings.ranking_games(teams, origins), STATS["RT/PJ"])
    # A tiene más rebotes en total (60), pero con un partido más: B coge más por partido.
    assert table.index.tolist() == ["B", "A", "C"]
    assert table["total"].to_dict() == {"A": 60, "B": 32, "C": 25}
    assert average == pytest.approx(117 / 4, abs=0.06)


def test_fewer_is_better_and_ties_share_rank():
    teams, origins = _tables([("A", "B"), ("C", "D")])
    teams["PER"] = teams["team"].map({"A": 15, "B": 10, "C": 10, "D": 20})
    table, _ = rankings.ranking(rankings.ranking_games(teams, origins), STATS["PER/PJ"])
    assert table["puesto"].to_dict() == {"B": 1, "C": 1, "A": 3, "D": 4}


def test_no_attempts_goes_last():
    teams, origins = _tables([("A", "B")])
    teams.loc[teams["team"] == "A", ["T3M", "T3A"]] = 0
    table, _ = rankings.ranking(rankings.ranking_games(teams, origins), STATS["T3%"])
    assert table.index.tolist() == ["B", "A"]
    assert pd.isna(table.loc["A", "valor"])


def test_confidence_needs_games():
    few = rankings.ranking_games(*_tables([("A", "B")] * 3))
    assert rankings.ranking(few, STATS["RT/PJ"])[0]["z"].isna().all()
    # Con más de 20 grados de libertad se mide la variabilidad de cada cifra.
    many_teams, origins = _tables([("A", "B")] * 12)
    many_teams.loc[many_teams["team"] == "A", "RD"] += 30
    z = rankings.ranking(rankings.ranking_games(many_teams, origins), STATS["RT/PJ"])[0]["z"]
    assert z["A"] > 2
    assert z["B"] < -2


def test_same_figures_as_league_table():
    teams, origins = _tables([("A", "B"), ("C", "D"), ("A", "C"), ("B", "D")])
    games = rankings.ranking_games(teams, origins)
    table = league.league_table(teams)
    for term in ["RITMO", "ORtg", "DRtg", "NETO", "eFG%", "PER%", "RO%", "eFG% rival",
                 "RO% rival"]:  # fmt: skip
        values = rankings.ranking(games, STATS[term])[0]["valor"]
        for team in table.index:
            assert values[team] == pytest.approx(table.loc[team, term]), term
