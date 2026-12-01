"""E14 (S30): reserva atómica de la corrida de actualización, sin red ni Supabase.

``BaseConReserva`` es una base en memoria cuyo ``rpc("reservar_actualizacion", ...)`` replica en Python, bajo un
``threading.Lock`` (el equivalente de ``pg_advisory_xact_lock``), la función SQL de
``supabase/migraciones/005_reserva_actualizacion.sql``. Si cambia una, hay que cambiar la otra.
"""
import re
import threading
import time
import types
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

import actualizar as a

RAIZ = Path(__file__).resolve().parent.parent
MIGRACION = RAIZ / "supabase" / "migraciones" / "005_reserva_actualizacion.sql"
AHORA = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)  # 09:00 en Chile (UTC-3)
PARAMS_APP = {"p_origen": "app", "p_espera_min": 15, "p_en_curso_max": 20}


def _hora_chile(t: datetime) -> str:
    return pd.Timestamp(t).tz_convert("America/Santiago").strftime("%d-%m-%Y %H:%M")


class BaseConReserva:
    """Tabla ``actualizaciones`` en memoria con la reserva de la migración 005 (mismo orden y mismos textos)."""

    def __init__(self, filas=None, ahora=None):
        self.filas = [dict(f) for f in (filas or [])]
        self.ahora = ahora  # None: reloj real (pruebas con hilos)
        self.ops = []
        self._candado = threading.Lock()

    def _now(self):
        return self.ahora or datetime.now(timezone.utc)

    def rpc(self, nombre, params):
        assert nombre == "reservar_actualizacion"
        self.ops.append(("rpc", nombre, dict(params)))
        with self._candado:  # pg_advisory_xact_lock
            ahora = self._now()
            for f in self.filas:  # corridas en_curso viejas: error «sin cerrar»
                if f["estado"] == "en_curso" and f["inicio"] <= ahora - timedelta(minutes=params["p_en_curso_max"]):
                    f.update(estado="error", fin=ahora, detalle="sin cerrar")
            en_curso = sorted((f for f in self.filas if f["estado"] == "en_curso"), key=lambda f: f["inicio"])
            if en_curso:
                inicio = en_curso[-1]["inicio"]
                return [{"id": None, "motivo": "Ya hay una actualización en curso. "
                                              f"Empezó el {_hora_chile(inicio)} (hora de Chile)."}]
            if (params["p_origen"] or "") != "rutina":
                oks = sorted((f for f in self.filas if f["estado"] == "ok"), key=lambda f: f["inicio"])
                if oks and ahora - oks[-1]["inicio"] < timedelta(minutes=params["p_espera_min"]):
                    inicio = oks[-1]["inicio"]
                    minutos = int((ahora - inicio).total_seconds() // 60)
                    return [{"id": None, "motivo": f"La última actualización fue hace {minutos} min; espera "
                                                   f"{params['p_espera_min']} min entre corridas. "
                                                   f"Empezó el {_hora_chile(inicio)} (hora de Chile)."}]
            nuevo = {"id": max([f["id"] for f in self.filas], default=0) + 1, "inicio": ahora, "fin": None,
                     "origen": params["p_origen"] or "manual", "estado": "en_curso", "detalle": None}
            self.filas.append(nuevo)
            return [{"id": nuevo["id"], "motivo": None}]

    def leer(self, tabla, orden=None, columnas="*", **f):
        self.ops.append(("leer", tabla))
        if tabla == "actualizaciones":
            return pd.DataFrame(sorted(self.filas, key=lambda x: x["inicio"]))
        return pd.DataFrame()

    def insertar(self, tabla, fila):
        self.ops.append(("insertar", tabla, dict(fila)))
        return {"id": 99, **fila}

    def actualizar(self, tabla, valores, **f):
        self.ops.append(("actualizar", tabla, dict(valores), dict(f)))
        for fila in self.filas:
            if all(fila.get(k) == v for k, v in f.items()):
                fila.update(valores)
        return 1

    def escrituras(self):
        return [o for o in self.ops if o[0] in ("insertar", "actualizar")]


def _fila(id_, minutos, estado, origen="app"):
    return {"id": id_, "inicio": AHORA - timedelta(minutes=minutos), "fin": None, "origen": origen,
            "estado": estado, "detalle": None}


@pytest.fixture
def ligas(monkeypatch):
    """Ligas falsas: registran cada llamada y no tocan la red."""
    llamadas = []

    def liga(db, liga, t, log=print):
        llamadas.append(liga)
        return {"liga": liga, "temporada": t, "nuevos": 1, "malos": []}

    monkeypatch.setattr(a, "actualizar_liga", liga)
    monkeypatch.setattr(a, "actualizar_chile", lambda db, t, log=print: liga(db, "CHI", t, log))
    return llamadas


def _correr(db, origen="app", log=None):
    return a.actualizar_todo(db, ["ENG"], origen=origen, log=log or (lambda *_: None), hoy=date(2026, 11, 30))


# ----------------------------------------------------------------------------- reserva concedida
def test_reserva_concedida_corre_y_cierra_la_fila_reservada(ligas):
    db = BaseConReserva(ahora=AHORA)
    res = _correr(db)
    assert db.ops[0] == ("rpc", "reservar_actualizacion", PARAMS_APP)
    assert ligas == ["ENG"] and res == [{"liga": "ENG", "temporada": 2026, "nuevos": 1, "malos": []}]
    assert not [o for o in db.ops if o[0] == "insertar"]  # la fila la creó la reserva
    cierre = db.ops[-1]
    assert cierre[:2] == ("actualizar", "actualizaciones") and cierre[3] == {"id": 1}
    assert cierre[2]["estado"] == "ok" and "ENG 2026: 1 partidos nuevos" in cierre[2]["detalle"]
    assert db.filas[0]["estado"] == "ok" and db.filas[0]["origen"] == "app"


def test_reserva_pasa_origen_espera_y_maximo(ligas):
    db = BaseConReserva(ahora=AHORA)
    _correr(db, origen="rutina")
    assert db.ops[0] == ("rpc", "reservar_actualizacion",
                         {"p_origen": "rutina", "p_espera_min": a.ESPERA_MINUTOS, "p_en_curso_max": a.EN_CURSO_MAXIMO})


# ----------------------------------------------------------------------------- reserva rechazada
def test_rechazada_si_hay_una_en_curso_no_escribe_nada(ligas):
    db = BaseConReserva([_fila(1, 5, "en_curso")], ahora=AHORA)
    antes = [dict(f) for f in db.filas]
    log = []
    res = _correr(db, log=log.append)
    motivo = "Ya hay una actualización en curso. Empezó el 30-11-2026 08:55 (hora de Chile)."
    assert res == [{"rechazada": motivo}]
    assert ligas == [] and db.escrituras() == [] and db.filas == antes
    assert motivo in log


def test_rechazada_por_espera_desde_la_app_pero_no_para_la_rutina(ligas):
    db = BaseConReserva([_fila(1, 5, "ok")], ahora=AHORA)
    res = _correr(db, origen="app")
    assert res == [{"rechazada": "La última actualización fue hace 5 min; espera 15 min entre corridas. "
                                 "Empezó el 30-11-2026 08:55 (hora de Chile)."}]
    assert ligas == [] and db.escrituras() == [] and len(db.filas) == 1
    res = _correr(db, origen="rutina")
    assert "rechazada" not in res[0] and ligas == ["ENG"]
    assert [f["origen"] for f in db.filas] == ["app", "rutina"] and db.filas[1]["estado"] == "ok"


@pytest.mark.parametrize("minutos,concedida", [(14, False), (15, True), (30, True)])
def test_borde_de_la_espera(ligas, minutos, concedida):
    db = BaseConReserva([_fila(1, minutos, "ok")], ahora=AHORA)
    res = _correr(db)
    assert ("rechazada" not in res[0]) is concedida


def test_la_espera_mira_la_ultima_ok_aunque_despues_haya_un_error(ligas):
    db = BaseConReserva([_fila(1, 10, "ok"), _fila(2, 3, "error")], ahora=AHORA)
    res = _correr(db)
    assert res[0]["rechazada"].startswith("La última actualización fue hace 10 min; espera 15 min")


# ----------------------------------------------------------------------------- en curso viejo
@pytest.mark.parametrize("minutos,liberada", [(19, False), (20, True), (45, True)])
def test_en_curso_viejo_se_cierra_sin_cerrar_y_se_concede(ligas, minutos, liberada):
    db = BaseConReserva([_fila(1, minutos, "en_curso")], ahora=AHORA)
    res = _correr(db)
    if liberada:
        assert db.filas[0]["estado"] == "error" and db.filas[0]["detalle"] == "sin cerrar"
        assert db.filas[0]["fin"] == AHORA
        assert "rechazada" not in res[0] and ligas == ["ENG"] and db.filas[1]["estado"] == "ok"
    else:
        assert db.filas[0]["estado"] == "en_curso" and res[0]["rechazada"].startswith("Ya hay una actualización")


# ----------------------------------------------------------------------------- dos a la vez
def test_dos_llamadas_casi_simultaneas_un_solo_ganador(monkeypatch):
    llamadas = []

    def liga_lenta(db, liga, t, log=print):
        llamadas.append(threading.current_thread().name)
        time.sleep(0.3)
        return {"liga": liga, "temporada": t, "nuevos": 0, "malos": []}

    monkeypatch.setattr(a, "actualizar_liga", liga_lenta)
    db = BaseConReserva()  # reloj real
    barrera, resultados = threading.Barrier(2), {}

    def correr(nombre):
        barrera.wait()
        resultados[nombre] = _correr(db, origen="app")

    hilos = [threading.Thread(target=correr, args=(n,), name=n) for n in ("uno", "dos")]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join(10)
    assert len(set(llamadas)) == 1 and len(llamadas) == 1
    ganador = llamadas[0]
    perdedor = "dos" if ganador == "uno" else "uno"
    assert "rechazada" not in resultados[ganador][0]
    assert resultados[perdedor] == [{"rechazada": resultados[perdedor][0]["rechazada"]}]
    assert resultados[perdedor][0]["rechazada"].startswith("Ya hay una actualización en curso.")
    assert len(db.filas) == 1 and db.filas[0]["estado"] == "ok"
    assert len([o for o in db.ops if o[0] == "actualizar"]) == 1 and not [o for o in db.ops if o[0] == "insertar"]


# ----------------------------------------------------------------------------- sin la migración 005
class BaseSinFuncion(BaseConReserva):
    def rpc(self, nombre, params):
        self.ops.append(("rpc", nombre, dict(params)))
        raise RuntimeError("Could not find the function public.reservar_actualizacion")


def test_sin_la_funcion_sigue_como_hoy(ligas):
    db = BaseSinFuncion([_fila(1, 5, "ok")], ahora=AHORA)
    res = _correr(db, origen="manual")  # la línea de comandos nunca esperaba
    assert ligas == ["ENG"] and "rechazada" not in res[0]
    assert ("insertar", "actualizaciones", {"origen": "manual", "estado": "en_curso"}) in db.ops
    assert db.ops[-1][:2] == ("actualizar", "actualizaciones") and db.ops[-1][3] == {"id": 99}


def test_sin_la_funcion_la_app_respeta_la_espera_como_hoy(ligas):
    db = BaseSinFuncion([_fila(1, 5, "ok")], ahora=None)
    db.filas[0]["inicio"] = datetime.now(timezone.utc) - timedelta(minutes=5)
    res = _correr(db, origen="app")
    assert res == [{"rechazada": "La última actualización fue hace 5 min; espera 15 min entre corridas."}]
    assert ligas == [] and db.escrituras() == []


def test_base_sin_rpc_sigue_como_hoy(ligas):
    """Una base sin ``rpc`` (p. ej. otra base falsa) también sigue el camino anterior."""
    db = BaseConReserva(ahora=AHORA)
    plano = types.SimpleNamespace(leer=db.leer, insertar=db.insertar, actualizar=db.actualizar)
    res = _correr(plano, origen="test")
    assert ligas == ["ENG"] and "rechazada" not in res[0]
    assert ("insertar", "actualizaciones", {"origen": "test", "estado": "en_curso"}) in db.ops


# ----------------------------------------------------------------------------- línea de comandos
@pytest.mark.parametrize("origen", ["rutina", "manual"])
def test_main_rechazada_sale_con_cero_y_avisa(monkeypatch, capsys, ligas, origen):
    import sys
    db = BaseConReserva([_fila(1, 5, "en_curso")])
    db.filas[0]["inicio"] = datetime.now(timezone.utc) - timedelta(minutes=5)
    modulo = types.ModuleType("db_supabase")
    modulo.rpc, modulo.leer, modulo.insertar, modulo.actualizar = db.rpc, db.leer, db.insertar, db.actualizar
    monkeypatch.setitem(sys.modules, "db_supabase", modulo)
    assert a.main(["ENG", "--origen", origen]) == 0
    salida = capsys.readouterr().out
    assert "Ya hay una actualización en curso." in salida and ligas == [] and db.escrituras() == []


def test_resumen_texto_de_una_rechazada():
    assert a.resumen_texto([{"rechazada": "Ya hay una actualización en curso."}]) == \
        "No se actualizó: Ya hay una actualización en curso."


# ----------------------------------------------------------------------------- db_supabase.rpc
def test_db_supabase_rpc_usa_el_cliente_de_escritura(monkeypatch):
    import db_supabase
    llamadas = []

    class Cliente:
        def schema(self, s):
            llamadas.append(("schema", s))
            return self

        def rpc(self, nombre, params):
            llamadas.append(("rpc", nombre, params))
            return types.SimpleNamespace(execute=lambda: types.SimpleNamespace(data=[{"id": 3, "motivo": None}]))

    monkeypatch.setattr(db_supabase, "cliente_escritura", lambda: Cliente())
    monkeypatch.setattr(db_supabase, "cliente", lambda: pytest.fail("rpc debe usar el cliente de escritura"))
    assert db_supabase.rpc("reservar_actualizacion", PARAMS_APP) == [{"id": 3, "motivo": None}]
    assert ("rpc", "reservar_actualizacion", PARAMS_APP) in llamadas


# ----------------------------------------------------------------------------- migración 005 (estática)
def _sql():
    texto = MIGRACION.read_text(encoding="utf-8")
    return re.sub(r"--[^\n]*", "", texto).lower()  # sin comentarios


def test_migracion_005_funcion_segura():
    sql = _sql()
    assert re.search(r"create or replace function\s+(public\.)?reservar_actualizacion\s*\(\s*p_origen text,\s*"
                     r"p_espera_min int(eger)?,\s*p_en_curso_max int(eger)?\s*\)", sql)
    assert re.search(r"returns table\s*\(\s*id bigint,\s*motivo text\s*\)", sql)
    assert "language plpgsql" in sql and "security definer" in sql
    assert re.search(r"set search_path\s*=\s*public", sql)
    assert re.search(r"pg_advisory_xact_lock\(\s*\d+\s*\)", sql)
    assert re.search(r"revoke all on function\s+(public\.)?reservar_actualizacion\([^)]*\)\s+from public,\s*anon,"
                     r"\s*authenticated", sql)
    assert re.search(r"grant execute on function\s+(public\.)?reservar_actualizacion\([^)]*\)\s+to service_role", sql)
    assert "'sin cerrar'" in sql and "'rutina'" in sql


def test_migracion_005_indice_unico_parcial():
    sql = _sql()
    assert re.search(r"create unique index if not exists \w+\s+on\s+(public\.)?actualizaciones\s*\([^)]*\)\s*"
                     r"where estado\s*=\s*'en_curso'", sql)


def test_migracion_005_textos_iguales_a_los_de_puede_correr():
    texto = MIGRACION.read_text(encoding="utf-8")
    assert "Ya hay una actualización en curso." in texto
    assert "La última actualización fue hace %s min; espera %s min entre corridas." in texto
    assert "(hora de Chile)" in texto and "America/Santiago" in texto
    assert texto.lstrip().startswith("-- 005") and "Para deshacer" in texto


# ----------------------------------------------------------------------------- B1 del verificador (L49)
@pytest.mark.parametrize("origen", ["rutina", "manual", "app"])
@pytest.mark.parametrize("exc", [
    __import__("postgrest.exceptions", fromlist=["APIError"]).APIError({"code": "42501", "message": "permission denied"}),
    ConnectionError("timed out"),
    __import__("postgrest.exceptions", fromlist=["APIError"]).APIError({"code": "23505", "message": "duplicate key"}),
])
def test_error_de_la_reserva_que_no_es_funcion_inexistente_no_actualiza(monkeypatch, exc, origen):
    import pandas as pd
    import actualizar as A
    ran, writes = [], []

    class DB:
        def rpc(self, *a):
            raise exc

        def insertar(self, *a):
            writes.append(a)
            return {"id": 1}

        def actualizar(self, *a, **k):
            writes.append(a)

        def leer(self, *a, **k):
            return pd.DataFrame()

    monkeypatch.setattr(A, "actualizar_liga", lambda db, l, t, log: ran.append(l) or {"liga": l, "temporada": t, "nuevos": 0})
    monkeypatch.setattr(A, "actualizar_chile", lambda db, t, log: ran.append("CHI") or {"liga": "CHI", "temporada": t, "nuevos": 0})
    res = A.actualizar_todo(DB(), ["ARG"], origen=origen, log=lambda *_: None)
    assert ran == [] and writes == []
    assert res[0]["rechazada"].startswith("No se pudo reservar la actualización: ")


def test_funcion_inexistente_por_codigo_pgrst202_sigue_como_hoy(monkeypatch):
    import pandas as pd
    import actualizar as A
    from postgrest.exceptions import APIError
    ran = []

    class DB:
        def rpc(self, *a):
            raise APIError({"code": "PGRST202", "message": "Could not find the function"})

        def insertar(self, *a):
            return {"id": 1}

        def actualizar(self, *a, **k):
            pass

        def leer(self, *a, **k):
            return pd.DataFrame()

    monkeypatch.setattr(A, "actualizar_liga", lambda db, l, t, log: ran.append(l) or {"liga": l, "temporada": t, "nuevos": 0})
    A.actualizar_todo(DB(), ["ARG"], origen="rutina", log=lambda *_: None, hoy=__import__("datetime").date(2026, 12, 1))
    assert ran == ["ARG"]


def test_main_sale_con_1_si_no_se_pudo_reservar(monkeypatch):  # L49
    import sys, types
    import actualizar as A
    monkeypatch.setitem(sys.modules, "db_supabase", types.ModuleType("db_supabase"))
    monkeypatch.setattr(A, "actualizar_todo",
                        lambda *a, **k: [{"rechazada": "No se pudo reservar la actualización: timed out"}])
    assert A.main(["ARG"]) == 1
    monkeypatch.setattr(A, "actualizar_todo", lambda *a, **k: [{"rechazada": "Ya hay una actualización en curso."}])
    assert A.main(["ARG"]) == 0
