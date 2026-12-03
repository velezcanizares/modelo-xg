"""Respuestas sintéticas de OddsPapi v4 con la forma de la documentación (sin red) para las pruebas de ``cuotas/``."""
import copy

CLAVE = "clave-secreta-12345"

TORNEOS = [
    {"tournamentId": 17, "tournamentName": "Premier League", "categoryName": "England"},
    {"tournamentId": 120, "tournamentName": "Primera B", "categoryName": "Chile"},
    {"tournamentId": 85, "tournamentName": "Primera División", "categoryName": "Chile"},
    {"tournamentId": 86, "tournamentName": "Primera División", "categoryName": "Argentina"},
]


def _mercado(mid, tipo, handicap, lados=("Over", "Under"), periodo="fulltime", sport=10):
    return {"marketId": mid, "marketName": f"{tipo} {handicap}", "sportId": sport, "handicap": handicap,
            "period": periodo, "marketType": tipo,
            "outcomes": [{"outcomeId": mid, "outcomeName": lados[0]}, {"outcomeId": mid + 1, "outcomeName": lados[1]}]}


# Catálogo: tiene goles (1.5, 2.5, 3.5), BTTS, córners totales 9.5, córners del local 4.5 y tarjetas 4.5;
# NO tiene córners de la visita ni tarjetas por equipo (esos mercados quedan sin cuota); incluye ruidos.
CATALOGO = [
    {"marketId": 101, "marketName": "Full Time Result", "sportId": 10, "handicap": 0, "period": "fulltime",
     "marketType": "1x2", "outcomes": [{"outcomeId": 101, "outcomeName": "1"}, {"outcomeId": 102, "outcomeName": "X"},
                                       {"outcomeId": 103, "outcomeName": "2"}]},
    _mercado(104, "btts", 0, ("Yes", "No")),
    _mercado(106, "totals", 0.5),
    _mercado(1010, "totals", 1.5),
    _mercado(1011, "totals", 2.5),
    _mercado(1012, "totals", 3.5),
    _mercado(3000, "totals", 2.5, periodo="1sthalf"),            # otro período: se ignora
    _mercado(4000, "totals", 2.5, sport=11),                      # otro deporte: se ignora
    _mercado(10767, "totals-corners", 9.5),
    _mercado(101412, "teamtotals-corners-team1", 4.5),
    _mercado(10914, "totals-bookings", 4.5),
]

FIXTURES = [
    {"fixtureId": "id1", "participant1Id": 1, "participant2Id": 2, "statusId": 0, "tournamentId": 85,
     "startTime": "2030-03-14T23:30:00.000Z", "participant1Name": "Universidad de Chile",
     "participant2Name": "Colo Colo"},
    {"fixtureId": "id2", "participant1Id": 3, "participant2Id": 4, "statusId": 0, "tournamentId": 85,
     "startTime": "2030-03-18T20:00:00.000Z", "participant1Name": "Audax Italiano",
     "participant2Name": "Club De Deportes Nublense"},
    {"fixtureId": "id3", "participant1Id": 5, "participant2Id": 6, "statusId": 0, "tournamentId": 85,
     "startTime": "2030-03-19T20:00:00.000Z", "participant1Name": "Equipo Desconocido FC",
     "participant2Name": "Colo Colo"},
]


def _precio(p, resultado, cambio="2030-03-12T10:00:00.000Z", activo=True):
    return {"players": {"0": {"active": activo, "bookmakerOutcomeId": resultado, "changedAt": cambio,
                              "price": p, "playerName": None}}}


def _mkt(mid, p_si, p_no, **kw):
    return {"bookmakerMarketId": f"line/{mid}", "marketActive": True,
            "outcomes": {str(mid): _precio(p_si, "x/over", **kw), str(mid + 1): _precio(p_no, "x/under", **kw)}}


def _partido_con_cuotas(fid, **mercados):
    return {"fixtureId": fid, "startTime": "2030-03-14T23:30:00.000Z", "hasOdds": True,
            "bookmakerOdds": {"pinnacle": {"bookmakerIsActive": True, "suspended": False, "markets": mercados}}}


def odds_lista():
    """Forma de lista (un objeto por partido), con sus nombres solo en /fixtures."""
    return [
        _partido_con_cuotas("id1", **{
            "1011": _mkt(1011, 1.80, 2.10),              # goles_mas_2.5: 1/1.8 = .5556 ; 1/2.1 = .4762
            "1012": _mkt(1012, 3.20, 1.36),              # goles_mas_3.5
            "104": _mkt(104, 1.90, 1.95),                # ambos_marcan (Yes/No)
            "10767": _mkt(10767, 2.00, 1.85),            # corners_mas_9.5
            "101412": _mkt(101412, 2.20, 1.70),          # corners_local_mas_4.5
            "10914": _mkt(10914, 1.50, 2.60),            # tarjetas_mas_4.5
            "101": {"marketActive": True, "outcomes": {"101": _precio(2.0, "1")}},   # 1x2: sin mapeo
            "999999": _mkt(999999, 1.7, 2.1),            # id no resuelto
        }),
        _partido_con_cuotas("id2", **{"1011": _mkt(1011, 2.50, 1.55)}),
        _partido_con_cuotas("id3", **{"1011": _mkt(1011, 2.50, 1.55)}),
    ]


def odds_objeto():
    """Forma de objeto: un solo partido suelto, o la lista bajo la clave ``data``."""
    return {"data": odds_lista()}


def copia(x):
    return copy.deepcopy(x)
