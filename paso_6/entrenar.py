"""Modelo de variación del precio de gasolina 95 E5 a siete días."""
from pathlib import Path
import warnings

import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

BASE = Path(__file__).resolve().parent
INICIO = np.datetime64("2024-12-08")
FIN = np.datetime64("2026-12-07")
FECHAS = np.arange(INICIO, FIN + 1)
SEMILLA = 73
RETARDOS = (1, 2, 3, 7, 14, 28)
VARIABLES = ["precio", "diferencia_mediana", "dia_semana"] + [
    f"{tipo}_{k}d" for k in RETARDOS for tipo in ("cambio_estacion", "cambio_mediana", "fraccion_subidas", "fraccion_bajadas")
]


def panel():
    """Construye una matriz diaria en milésimas de euro por litro."""
    carpeta = BASE.parent / "paso_4/parquet"
    with duckdb.connect(config={"threads": 2}) as con:
        con.execute("CREATE VIEW p AS SELECT * FROM read_parquet('" +
                    str(carpeta / "*.parquet").replace("'", "''") +
                    "') WHERE carburante='Gasolina 95 E5' AND tipo_venta='P'")
        ids = pd.Index([r[0] for r in con.execute("SELECT DISTINCT ideess FROM p ORDER BY ideess").fetchall()])
        precios = np.full((len(FECHAS), len(ids)), np.nan, np.float32)
        for archivo in sorted(carpeta.glob("*.parquet")):
            filas = con.execute("""SELECT fecha::DATE AS dia, ideess,
                (precio_publicado::DECIMAL(9,4)*1000)::FLOAT AS precio
                FROM read_parquet(?) WHERE carburante='Gasolina 95 E5' AND tipo_venta='P'
                """, [str(archivo)]).fetchnumpy()
            dias = (filas["dia"].astype("datetime64[D]") - INICIO).astype(int)
            precios[dias, ids.get_indexer(filas["ideess"])] = filas["precio"]
    return precios, ids


def mercado(precios):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        mediana = np.nanmedian(precios, axis=1)
    series = {}
    for k in RETARDOS:
        delta = precios[k:] - precios[:-k]
        n = np.isfinite(delta).sum(axis=1)
        for nombre, cuenta in [("subidas", (delta > 0).sum(axis=1)), ("bajadas", (delta < 0).sum(axis=1))]:
            valores = np.full(len(precios), np.nan)
            np.divide(cuenta, n, out=valores[k:], where=n > 0)
            series[k, nombre] = valores
    return mediana, series


def variables(precios, mercado_dia, t, i):
    mediana, series = mercado_dia
    p = precios[t, i]
    columnas = [p, p - mediana[t], np.full(len(i), (t + 6) % 7)]
    for k in RETARDOS:
        pasado = precios[t-k, i] if t >= k else np.nan
        cambio = mediana[t] - mediana[t-k] if t >= k else np.nan
        columnas.extend([p - pasado, np.full(len(i), cambio),
                         np.full(len(i), series[k, "subidas"][t]), np.full(len(i), series[k, "bajadas"][t])])
    return np.column_stack(columnas).astype(np.float32)


def muestras(precios, contexto, desde, hasta, limite=None):
    rng = np.random.default_rng(SEMILLA)
    for t, fecha in enumerate(FECHAS[:-7]):
        objetivo = fecha + 7
        if not np.datetime64(desde) <= objetivo <= np.datetime64(hasta):
            continue
        i = np.flatnonzero(np.isfinite(precios[t]) & np.isfinite(precios[t+7]))
        if limite and len(i) > limite:
            i = rng.choice(i, limite, replace=False)
        if len(i):
            yield t, i, variables(precios, contexto, t, i), (precios[t+7,i] - precios[t,i]) / 10


def entrenar(precios, contexto, fin, parametros):
    lotes = list(muestras(precios, contexto, "2024-12-15", fin, 800))
    modelo = HistGradientBoostingRegressor(loss="absolute_error", learning_rate=0.07,
        max_iter=100, early_stopping=False, random_state=SEMILLA, **parametros)
    return modelo.fit(np.concatenate([x for _, _, x, _ in lotes]), np.concatenate([y for _, _, _, y in lotes]))


def metricas(error):
    return {"pares": len(error), "mae": np.abs(error).mean(),
            "rmse": np.sqrt(np.square(error).mean()), "sesgo": error.mean()}


def ejecutar():
    precios, ids = panel()
    contexto = mercado(precios)
    # La última etiqueta de entrenamiento es anterior a la primera emisión de validación.
    candidatos = [{"max_leaf_nodes": n, "min_samples_leaf": 100} for n in (7, 15)]
    opciones = []
    for parametros in candidatos:
        modelo = entrenar(precios, contexto, "2026-06-23", parametros)
        resultados = [(modelo.predict(x), y) for _, _, x, y in muestras(precios, contexto, "2026-07-01", "2026-08-31")]
        pred, real = [np.concatenate(a) for a in zip(*resultados)]
        for peso in (0, 0.5, 1):
            opciones.append({**parametros, "peso_modelo": peso, **metricas(pred*peso-real)})
    pd.DataFrame(opciones).to_csv(BASE/"validacion.csv", index=False)
    mejor = min(opciones, key=lambda a: (a["mae"], a["rmse"]))
    parametros = {k: mejor[k] for k in candidatos[0]}
    peso = mejor["peso_modelo"]
    modelo = entrenar(precios, contexto, "2026-08-31", parametros)
    joblib.dump({"modelo": modelo, "peso_modelo": peso, "variables": VARIABLES,
                 "unidad_salida": "cambio en centimos por litro"}, BASE/"modelo.joblib", compress=3)
    tramos = []
    for t, i, x, real in muestras(precios, contexto, "2026-09-08", "2026-12-07"):
        puro = modelo.predict(x)
        pred = peso * puro
        partes = pd.DataFrame({"fecha": str(FECHAS[t+7]), "ideess": ids[i],
                               "referencia": -real, "estrategia_elegida": pred-real, "hgb_puro": puro-real})
        tramos.append(partes)
        if FECHAS[t] == np.datetime64("2026-11-03"):
            ejemplo = partes.copy()
            ejemplo["precio_emision_eur_l"] = precios[t,i]/1000
            ejemplo["prediccion_eur_l"] = precios[t,i]/1000 + pred/100
            ejemplo["hgb_eur_l"] = precios[t,i]/1000 + puro/100
            ejemplo["observado_eur_l"] = precios[t+7,i]/1000
            ejemplo[ejemplo.ideess=="4669"].to_csv(BASE/"ejemplo.csv", index=False)
    datos = pd.concat(tramos, ignore_index=True)
    datos["mes"] = datos.fecha.str[:7]
    for nombre, grupos in [("resumen", [("total", datos)]), ("mensual", datos.groupby("mes")),
                           ("diario", datos.groupby("fecha")), ("estaciones", datos.groupby("ideess"))]:
        filas = []
        for clave, g in grupos:
            for metodo in ("referencia","hgb_puro","estrategia_elegida"):
                filas.append({"grupo": clave, "metodo": metodo, **metricas(g[metodo].to_numpy(dtype=float))})
        pd.DataFrame(filas).to_csv(BASE/f"{nombre}.csv", index=False)
    print(mejor)
    print(pd.read_csv(BASE/"resumen.csv").to_string(index=False))


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        ejecutar()
