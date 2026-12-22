import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from leioa_stats import parse
from leioa_stats.metrics import league, rankings
from leioa_stats.web import build, charts

FIXTURES = Path(__file__).parent / "fixtures"
MATCH_99138 = {
    "id": "99138",
    "uid": "6aca8d4dd75749bb61a6e292",
    "round": 1,
    "datetime": "2026-10-10 19:15:00",
    "local": "LEIOA SBT",
    "visitor": "EASO BASKET",
    "local_score": 76,
    "visitor_score": 70,
}


@pytest.fixture
def site(tmp_path):
    """Genera la web con el partido 99138 como única jornada."""
    raw = tmp_path / "raw"
    shutil.copytree(FIXTURES / "99138", raw / "matches" / "99138")
    (raw / "matches.json").write_text(json.dumps([MATCH_99138]), encoding="utf-8")
    (raw / "upcoming.json").write_text(json.dumps([UPCOMING]), encoding="utf-8")
    out = tmp_path / "site"
    pages = build.build_site(raw, out, "LEIOA SBT")
    return out, pages


UPCOMING = {
    "id": "99999",
    "uid": None,
    "round": 2,
    "datetime": "2026-10-17 18:00:00",
    "local": "EASO BASKET",
    "visitor": "LEIOA SBT",
    "local_score": None,
    "visitor_score": None,
}


def test_build_site_creates_pages(site):
    out, pages = site
    assert pages == [
        out / "index.html",
        out / "partidos.html",
        out / "liga.html",
        out / "jugadores.html",
        out / "temporadas.html",
        out / "comparativa.html",
        out / "rankings.html",
        out / "partidos" / "99138.html",
        out / "previas" / "easo-basket.html",
        out / "equipos" / "leioa-sbt.html",
        out / "equipos" / "easo-basket.html",
    ]
    assert (out / "style.css").exists()
    assert (out / "players.js").exists()
    assert (out / "comparison.js").exists()
    # Fuentes y gráficos desde el propio hosting.
    assert (out / "plotly.min.js").stat().st_size > 1_000_000
    assert (out / "fonts" / "barlow-400.woff2").exists()


def test_next_match_links_to_rival_report(site):
    out, _ = site
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "Próximo partido · Jornada 2" in html
    assert '<span class="chip">17/10/2026 18:00</span>' in html
    assert '<span class="chip accent">Fuera</span>' in html
    assert 'href="equipos/easo-basket.html">Ver el informe del rival' in html
    assert 'href="previas/easo-basket.html">Ver la previa' in html


def test_team_page(site):
    out, _ = site
    html = (out / "equipos" / "easo-basket.html").read_text(encoding="utf-8")
    assert "Scouting" in html
    assert "Balance <strong>0-1</strong>" in html
    # Mapa de minutos, mapa del equipo y uno por cada uno de los 6 jugadores que más tiran.
    assert html.count('class="plotly-graph-div"') == 2 + build.TOP_SHOOTERS
    # Rotación, pérdidas por tipo, faltas y lo que concede la defensa.
    for text in ('id="rotacion"', "Minutos por jornada", "Pérdidas por partido, por tipo",
                 "Faltas por jugador", "Lo que concede su defensa"):  # fmt: skip
        assert text in html
    # Su partido contra el Leioa enlaza a la página del partido.
    assert 'href="../partidos/99138.html"' in html


@pytest.mark.parametrize(
    ("name", "expected"),
    [("ELABORADOS NATURALES VALLE DE EGÜÉS", "elaborados-naturales-valle-de-egues"),
     ("SPIRIT HOTELS & APARTMENTS SANTUTXU", "spirit-hotels-apartments-santutxu")],
)  # fmt: skip
def test_slug(name, expected):
    assert build.slug(name) == expected


def test_season_page(site):
    out, _ = site
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "<strong>1</strong><span>victorias" in html
    # Cifras destacadas con su puesto en la liga y barras de tiro por zonas.
    assert html.count('class="kpi"') == len(build.KPIS)
    assert 'class="zone-bar"' in html
    assert 'href="partidos/99138.html"' in html
    assert "Leioa SBT 76-70 Easo Basket" in html
    # Por cuartos y origen de los puntos, también en el scouting de cada equipo.
    for section in ('id="cuartos"', 'id="origen"'):
        assert section in html
        assert section in (out / "equipos" / "easo-basket.html").read_text(encoding="utf-8")
    assert "Iñigo Carneros Villar" in html
    assert html.count('class="plotly-graph-div"') == 1


def test_players_page(site):
    out, _ = site
    html = (out / "jugadores.html").read_text(encoding="utf-8")
    assert 'aria-current="page">Jugadores' in html
    # Todos los que han jugado tienen tarjeta; los de pocos minutos, en gris y sin on/off.
    players = parse.build_tables(out.parent / "raw")["players"]
    played = players[(players["team"] == "LEIOA SBT") & (players["MIN"] > 0)]
    assert html.count('<article class="player') == played["player"].nunique()
    few_cards = html.split('<article class="player few"')[1:]
    assert few_cards
    for card in few_cards:
        card = card.split("</article>")[0]
        assert "Pocos minutos" in card
        assert "En pista vs. banquillo" not in card
    assert html.count('data-few="1"') == len(few_cards)
    assert "Iñigo Carneros Villar" in html
    # Cada tarjeta lleva los valores con los que players.js la ordena.
    assert 'data-ts=""' not in html
    # La tabla completa sigue disponible.
    assert "Tabla completa de jugadores" in html


def test_comparison_page(site):
    out, _ = site
    html = (out / "comparativa.html").read_text(encoding="utf-8")
    # La comparativa cuelga de la página de la liga.
    assert 'aria-current="page">Liga' in html
    # Por defecto, con el próximo rival; el equipo propio no está en el desplegable.
    assert '<option value="easo-basket" selected>Easo Basket (próximo rival)</option>' in html
    assert '<option value="leioa-sbt"' not in html
    # Leioa ganó 76-70: sale mejor en puntos anotados y encajados.
    assert html.count('<tr data-direction="') == len(league.COMPARISON_COLUMNS)
    # Las cifras por partido van plegadas: dependen del ritmo.
    assert html.count(" data-extra>") == len(league.EXTRA_COLUMNS)
    assert '<td class="better">76 <small>1º</small></td>' in html
    assert '<td class="better">70 <small>1º</small></td>' in html
    # Desde la portada y desde el informe del rival se llega a la comparativa.
    index = (out / "index.html").read_text(encoding="utf-8")
    assert 'href="comparativa.html#easo-basket"' in index
    team = (out / "equipos" / "easo-basket.html").read_text(encoding="utf-8")
    assert 'href="../comparativa.html#easo-basket"' in team


def test_rankings_page(site):
    out, _ = site
    html = (out / "rankings.html").read_text(encoding="utf-8")
    assert 'aria-current="page">Liga' in html
    assert html.count('<details class="rank">') == len(rankings.STATS)
    # Leioa ganó 76-70: 1.º en puntos, con el total y los partidos en la lista.
    points = html.split('data-term="PTS/PJ"')[1].split("</details>")[0]
    assert "<b>1.º</b> <small>de 2</small>" in points
    assert "<td><b>76</b></td><td>76</td><td>1</td>" in points
    # Con un partido no se puede medir la confianza de una cifra de volumen.
    assert "Pocos partidos" in points
    for page in ("index.html", "liga.html"):
        assert 'href="rankings.html"' in (out / page).read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("own", "other", "direction", "expected"),
    [(50, 40, 1, "own"), (50, 40, -1, "other"), (50, 40, 0, None), (50, 50, 1, None),
     (float("nan"), 40, 1, None)],
)  # fmt: skip
def test_better(own, other, direction, expected):
    assert build.better(own, other, direction) == expected


def test_match_page(site):
    out, _ = site
    html = (out / "partidos" / "99138.html").read_text(encoding="utf-8")
    assert "Jornada 1 · 10/10/2026 19:15" in html
    assert "85,6 posesiones" in html
    # Marcador, mapa de tiros del Leioa y mapa de tiros del rival.
    assert html.count('class="plotly-graph-div"') == 3
    # Aviso de validación: el cambio no anotado del Easo.
    assert "Julen Ugarte Aparicio".upper() in html


def test_pages_are_not_indexed(site):
    # Salen nombres de jugadores: la web no debe aparecer en buscadores.
    _, pages = site
    for page in pages:
        assert '<meta name="robots" content="noindex, nofollow">' in page.read_text(
            encoding="utf-8"
        )


def test_pages_load_visit_log(site):
    # Cada página carga el diario de visitas con la ruta correcta a registrar.php.
    out, pages = site
    assert (out / "visits.js").exists()
    assert (out / "registrar.php").exists()
    assert (out / "informe.php").exists()
    assert (out / "comun.php").exists()
    index = (out / "index.html").read_text(encoding="utf-8")
    assert 'src="visits.js?v=' in index
    assert 'data-endpoint="registrar.php"' in index
    match = (out / "partidos" / "99138.html").read_text(encoding="utf-8")
    assert 'src="../visits.js?v=' in match
    assert 'data-endpoint="../registrar.php"' in match
    for page in pages:
        assert "visits.js?v=" in page.read_text(encoding="utf-8")


def test_pages_have_no_missing_values(site):
    _, pages = site
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert ">nan<" not in html.lower()
        assert ">None<" not in html


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("IÑIGO CARNEROS VILLAR", "Iñigo Carneros Villar"),
        ("LEIOA SBT", "Leioa SBT"),
        ("CB SANTURTZI SK", "CB Santurtzi SK"),
        ("NAVASKET 1DM", "Navasket 1DM"),
    ],
)
def test_display_name(name, expected):
    assert build.display_name(name) == expected


@pytest.mark.parametrize(("value", "expected"), [(88.8, "88,8"), (85.0, "85"), (1.18, "1,18")])
def test_number(value, expected):
    assert build.number(value) == expected


def test_shot_chart_splits_made_and_missed():
    shots = pd.DataFrame(
        [
            {
                "made": True,
                "x": 6,
                "y": 50,
                "player": "A",
                "value": 2,
                "distance": 0.1,
                "period": 1,
            },
            {
                "made": False,
                "x": 30,
                "y": 50,
                "player": "B",
                "value": 3,
                "distance": 6.8,
                "period": 2,
            },
            {
                "made": False,
                "x": 80,
                "y": 50,
                "player": "C",
                "value": 3,
                "distance": 20,
                "period": 2,
            },
        ]
    )
    fig = charts.shot_chart(shots)
    made, missed = fig.data
    assert len(made.x) == 1
    assert len(missed.x) == 2
    # Un lanzamiento desde campo propio se dibuja junto a la línea central.
    assert max(missed.y) < charts.HALF_COURT


def test_team_names_come_from_calendar(tmp_path):
    """Si el box score escribe distinto el nombre de un equipo, manda el del calendario."""
    raw = tmp_path / "raw"
    shutil.copytree(FIXTURES / "99138", raw / "matches" / "99138")
    renamed = {**MATCH_99138, "visitor": "EASO BASKET KE"}
    (raw / "matches.json").write_text(json.dumps([renamed]), encoding="utf-8")
    build.build_site(raw, tmp_path / "site", "LEIOA SBT")
    assert (tmp_path / "site" / "equipos" / "easo-basket-ke.html").exists()


def test_preview_page(site):
    out, _ = site
    html = (out / "previas" / "easo-basket.html").read_text(encoding="utf-8")
    assert "Leioa SBT – Easo Basket" in html
    assert "Jornada 2 · 17/10/2026 18:00 · Fuera" in html
    # Con un solo partido, ningún cruce se distingue del azar.
    assert "Ningún cruce se distingue todavía del azar" in html
    assert "Todos los cruces" in html
    # El menú lleva a la previa del próximo rival.
    index = (out / "index.html").read_text(encoding="utf-8")
    assert 'href="previas/easo-basket.html">Previa</a>' in index


def test_menu_and_new_pages(site):
    out, pages = site
    index = (out / "index.html").read_text(encoding="utf-8")
    # Seis entradas: Resumen, Previa, Jugadores, Partidos, Temporadas y Liga.
    menu = index.split('<nav class="tabs"')[1].split("</nav>")[0]
    assert menu.count("<a ") == 6
    assert "Datos hasta la jornada 1" in index
    games = (out / "partidos.html").read_text(encoding="utf-8")
    assert 'aria-current="page">Partidos' in games
    assert 'href="partidos/99138.html"' in games
    league = (out / "liga.html").read_text(encoding="utf-8")
    assert 'href="equipos/easo-basket.html"' in league
    assert "NETO aj." in league


def test_no_external_requests(site):
    # Ni Google Fonts ni la web de plotly: verían la IP de quien visita.
    _, pages = site
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert "fonts.googleapis" not in html
        assert "cdn.plot.ly" not in html


def test_charts_library_only_where_needed(site):
    out, _ = site
    assert "plotly.min.js" in (out / "index.html").read_text(encoding="utf-8")
    for page in ("jugadores.html", "comparativa.html", "liga.html", "previas/easo-basket.html"):
        assert "plotly.min.js" not in (out / page).read_text(encoding="utf-8"), page


def test_sections_fold(site):
    out, _ = site
    team = (out / "equipos" / "easo-basket.html").read_text(encoding="utf-8")

    # Rotación y jugadores, abiertos; el resto, plegado.
    def opens(section: str) -> bool:
        after = team.split(f'id="{section}">', 1)[1]
        return after.lstrip().startswith("<details open>")

    assert opens("rotacion")
    assert opens("jugadores")
    assert not opens("balon")
    preview = (out / "previas" / "easo-basket.html").read_text(encoding="utf-8")
    # La previa empieza por las claves y lleva botón para imprimir.
    assert preview.index('id="claves"') < preview.index('id="parar"')
    assert "data-print" in preview


def test_short_labels():
    from leioa_stats.format import short_labels

    assert short_labels(["IÑIGO CARNEROS VILLAR", "JON ALAVA AGUILETA"]) == [
        "I. Carneros",
        "J. Alava",
    ]
    # Si dos quedan iguales, se dejan completos.
    assert short_labels(["JON SAROBE A", "JUAN SAROBE B"]) == ["Jon Sarobe A", "Juan Sarobe B"]


def test_assets_carry_their_fingerprint(site):
    """El CSS y los scripts se enlazan con la huella de su contenido: una versión nueva tiene
    otra dirección y el navegador no usa la copia vieja."""
    out, pages = site
    version = build.asset_version(out / "style.css")
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert f"style.css?v={version}" in html
        assert 'style.css"' not in html
    assert f"glossary.js?v={build.asset_version(out / 'glossary.js')}" in (
        out / "index.html"
    ).read_text(encoding="utf-8")


def test_htaccess_makes_pages_revalidate(site):
    out, _ = site
    htaccess = (out / ".htaccess").read_text(encoding="utf-8")
    assert 'Header set Cache-Control "no-cache"' in htaccess
    assert '<FilesMatch "\\.html$">' in htaccess
