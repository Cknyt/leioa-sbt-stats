"""Ranking de la liga en cada cifra: total de la temporada, por partido y puesto de cada equipo.

- El puesto sale de la media por partido (o del porcentaje), no del total: cuando los equipos no
  han jugado los mismos partidos, el total favorece a quien ha jugado más.
- Los porcentajes y las cifras por posesión salen de los totales de la temporada, no de la media
  de cada partido. Las fórmulas son las de metrics/basic.py y metrics/advanced.py.
- Se ordena con la cifra redondeada, la que se ve: dos equipos con la misma comparten puesto.
- Media de la liga: todos los partidos juntos.

Fiabilidad: distancia a la media de la liga en errores estándar (metrics/confidence.py). El error
sale de cuánto varía la cifra de un partido a otro dentro de cada equipo. Mientras no hay
partidos suficientes para medirlo, se usan los valores por defecto y, si la cifra no tiene, no
se da ninguna fiabilidad (z vacío).
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from leioa_stats.metrics.advanced import FT_FACTOR, team_games
from leioa_stats.metrics.confidence import (
    DEFAULT_SPREAD,
    MIN_DEGREES_OF_FREEDOM,
    team_z,
)
from leioa_stats.metrics.origins import ORIGIN_COLUMNS


@dataclass(frozen=True)
class Stat:
    """Una cifra del ranking.

    `term` es su nombre en el glosario. `value` la calcula a partir de sumas, así que sirve igual
    para un partido, una temporada o la liga entera. `direction`: 1 = más es mejor, -1 = menos es
    mejor, 0 = ni mejor ni peor (estilo de juego; el 1.º es el más alto). `total` es la columna
    con el total de la temporada; `shots`, las de anotados e intentados de un porcentaje de tiro.
    """

    term: str
    name: str
    direction: int
    value: Callable[[pd.DataFrame], pd.Series]
    total: str | None = None
    shots: tuple[str, str] | None = None


def _count(term: str, name: str, direction: int, column: str) -> Stat:
    """Cifra de volumen: media por partido, con su total."""
    return Stat(term, name, direction, lambda t: t[column] / t["PJ"], total=column)


def _accuracy(term: str, name: str, direction: int, made: str, attempts: str) -> Stat:
    """Porcentaje de tiro: anotados / intentados."""
    return Stat(term, name, direction, lambda t: _pct(t[made], t[attempts]), shots=(made, attempts))


def _pct(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    return 100 * numerator / denominator.where(denominator > 0)


def _effective(side: str) -> Callable[[pd.DataFrame], pd.Series]:
    return lambda t: _pct(t[f"TCM{side}"] + 0.5 * t[f"T3M{side}"], t[f"TCA{side}"])


RANKINGS: list[tuple[str, str, list[Stat]]] = [
    ("puntos", "Puntos", [
        _count("PTS/PJ", "Puntos anotados", 1, "PTS"),
        _count("Encajados/PJ", "Puntos encajados", -1, "PTS_opp"),
        _count("DIF/PJ", "Diferencia de puntos", 1, "DIF"),
    ]),
    ("tiros-1", "Tiros de 1", [
        _count("T1M/PJ", "Tiros libres anotados", 1, "T1M"),
        _count("T1A/PJ", "Tiros libres intentados", 1, "T1A"),
        _accuracy("T1%", "% de tiros libres", 1, "T1M", "T1A"),
    ]),
    ("tiros-2", "Tiros de 2", [
        _count("T2M/PJ", "Tiros de 2 anotados", 1, "T2M"),
        _count("T2A/PJ", "Tiros de 2 intentados", 0, "T2A"),
        _accuracy("T2%", "% de tiros de 2", 1, "T2M", "T2A"),
    ]),
    ("tiros-3", "Tiros de 3", [
        _count("T3M/PJ", "Triples anotados", 1, "T3M"),
        _count("T3A/PJ", "Triples intentados", 0, "T3A"),
        _accuracy("T3%", "% de triples", 1, "T3M", "T3A"),
    ]),
    ("tiro-total", "Tiro en conjunto", [
        _accuracy("TC%", "% de tiros de campo", 1, "TCM", "TCA"),
        Stat("eFG%", "Acierto efectivo (eFG%)", 1, _effective("")),
        Stat("TS%", "Acierto real, con tiros libres (TS%)", 1,
             lambda t: _pct(t["PTS"], 2 * (t["TCA"] + FT_FACTOR * t["T1A"]))),
    ]),
    ("rebotes", "Rebotes", [
        _count("RT/PJ", "Rebotes totales", 1, "RT"),
        _count("RO/PJ", "Rebotes ofensivos", 1, "RO"),
        _count("RD/PJ", "Rebotes defensivos", 1, "RD"),
        Stat("RO%", "% de rebote ofensivo", 1, lambda t: _pct(t["RO"], t["RO"] + t["RD_opp"])),
    ]),
    ("balon", "Asistencias, pérdidas y robos", [
        _count("AS/PJ", "Asistencias", 1, "AS"),
        _count("PER/PJ", "Pérdidas", -1, "PER"),
        Stat("PER%", "Pérdidas por 100 posesiones", -1, lambda t: _pct(t["PER"], t["POSS"])),
        _count("REC/PJ", "Recuperaciones", 1, "REC"),
        _count("TAP/PJ", "Tapones", 1, "TAP"),
    ]),
    ("faltas", "Faltas y valoración", [
        _count("FP/PJ", "Faltas cometidas", -1, "FP"),
        _count("FR/PJ", "Faltas recibidas", 1, "FR"),
        _count("VAL/PJ", "Valoración", 1, "VAL"),
    ]),
    ("origen", "Origen de los puntos", [
        _count("2ª oportunidad/PJ", "Puntos de 2ª oportunidad", 1, "2ª oportunidad"),
        _count("Tras pérdida/PJ", "Puntos tras pérdida del rival", 1, "Tras pérdida"),
        _count("Contraataque/PJ", "Puntos al contraataque", 1, "Contraataque"),
    ]),
    ("ritmo", "Ritmo y eficiencia", [
        Stat("RITMO", "Ritmo", 0, lambda t: 40 * t["POSS"] / t["game_minutes"]),
        Stat("ORtg", "Ataque: puntos por 100 posesiones", 1, lambda t: _pct(t["PTS"], t["POSS"])),
        Stat("DRtg", "Defensa: encajados por 100 posesiones", -1,
             lambda t: _pct(t["PTS_opp"], t["POSS"])),
        Stat("NETO", "Neto por 100 posesiones", 1, lambda t: _pct(t["DIF"], t["POSS"])),
    ]),
    ("defensa", "Lo que permite a sus rivales", [
        _accuracy("T2% rival", "% de tiros de 2 del rival", -1, "T2M_opp", "T2A_opp"),
        _accuracy("T3% rival", "% de triples del rival", -1, "T3M_opp", "T3A_opp"),
        Stat("eFG% rival", "Acierto efectivo del rival (eFG%)", -1, _effective("_opp")),
        _count("RT/PJ rival", "Rebotes del rival", -1, "RT_opp"),
        Stat("RO% rival", "% de rebote ofensivo del rival", -1,
             lambda t: _pct(t["RO_opp"], t["RO_opp"] + t["RD"])),
        _count("AS/PJ rival", "Asistencias del rival", -1, "AS_opp"),
        _count("Forzadas/PJ", "Pérdidas forzadas al rival", 1, "PER_opp"),
    ]),
]  # fmt: skip
STATS = [stat for _, _, stats in RANKINGS for stat in stats]


def ranking_games(teams: pd.DataFrame, origins: pd.DataFrame) -> pd.DataFrame:
    """Una fila por equipo y partido con las columnas que usan las cifras del ranking."""
    teams = teams.merge(origins[["match_id", "team", *ORIGIN_COLUMNS]], on=["match_id", "team"])
    teams = teams.assign(
        RT=teams["RO"] + teams["RD"],
        TCM=teams["T2M"] + teams["T3M"],
        TCA=teams["T2A"] + teams["T3A"],
    )
    games = team_games(teams)
    return games.assign(PJ=1, DIF=games["PTS"] - games["PTS_opp"])


def _spread(games: pd.DataFrame, stat: Stat) -> float:
    """Variabilidad partido a partido de la cifra, dentro de cada equipo."""
    values = stat.value(games).astype(float)
    deviations = values - values.groupby(games["team"]).transform("mean")
    degrees = int(values.notna().sum()) - games["team"].nunique()
    if degrees < MIN_DEGREES_OF_FREEDOM:
        return DEFAULT_SPREAD.get(stat.term, float("nan"))
    return float(np.sqrt((deviations**2).sum() / degrees))


def ranking(games: pd.DataFrame, stat: Stat) -> tuple[pd.DataFrame, float]:
    """Todos los equipos ordenados del 1.º al último en una cifra, y la media de la liga.

    Columnas: puesto, valor, total (o anotados e intentados), PJ y z (positivo = mejor que la
    media; en las de estilo, por encima de la media).
    """
    totals = games.groupby("team").sum(numeric_only=True)
    league = totals.sum().to_frame().T
    average = float(stat.value(league).iloc[0])
    values = stat.value(totals).astype(float)
    table = pd.DataFrame({"valor": values.round(1), "PJ": totals["PJ"]})
    if stat.total:
        table["total"] = totals[stat.total]
    if stat.shots:
        table["anotados"], table["intentados"] = (totals[column] for column in stat.shots)
    ascending = stat.direction == -1
    # Un equipo sin dato (por ejemplo, un % sin intentos) va el último.
    table["puesto"] = (
        table["valor"].rank(ascending=ascending, method="min", na_option="bottom").astype(int)
    )
    spread = _spread(games, stat)
    table["z"] = [
        team_z(value, average, spread, played, stat.direction != -1) if spread > 0 else np.nan
        for value, played in zip(values, totals["PJ"], strict=True)
    ]
    # A igualdad de puesto, por nombre (el índice ya viene ordenado).
    return table.sort_values("puesto", kind="stable"), round(average, 1)
