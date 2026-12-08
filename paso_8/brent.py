"""¿Mejora la previsión de gasolina 95 E5 a siete días si se añade la cotización del Brent?

Repite el diseño temporal del paso 6 con y sin variables del Brent, para comparar en igualdad de condiciones.
Ejecutar desde la carpeta GasoPredict:  python paso_8/brent.py
"""
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

BASE = Path(__file__).resolve().parent
RAIZ = BASE.parent
sys.path.insert(0, str(RAIZ / "paso_6"))
from entrenar import FECHAS, SEMILLA, VARIABLES, mercado, metricas, panel, variables  # noqa: E402

DATOS = BASE / "datos"
# Se usa la cotización del día anterior a la emisión: la del mismo día cierra después que los precios del Ministerio.
RETRASO = 1
PLAZOS = (7, 14, 28)
VARIABLES_BRENT = ["brent_eur", *[f"brent_cambio_{k}d" for k in PLAZOS], "brent_vs_media_28d"]
CANDIDATOS = [{"max_leaf_nodes": n, "min_samples_leaf": 100} for n in (7, 15)]
PESOS = (0, 0.5, 1)


def leer_fred(ruta):
    """Lee un CSV descargado de FRED (columna de fecha y columna de valor; '.' o vacío = sin dato)."""
    datos = pd.read_csv(ruta, na_values=["."])
    fecha, valor = datos.columns[:2]
    serie = pd.Series(pd.to_numeric(datos[valor], errors="coerce").to_numpy(),
                      index=pd.to_datetime(datos[fecha]), name=valor).dropna()
    if serie.empty:
        raise ValueError(f"{ruta.name} no contiene valores")
    return serie.sort_index()


def brent_diario():
    """Brent en euros por barril, un valor por día natural, conocido al cierre de cada fecha de FECHAS."""
    usd = leer_fred(DATOS / "DCOILBRENTEU.csv")
    cambio = leer_fred(DATOS / "DEXUSEU.csv")  # dólares por euro
    inicio = pd.Timestamp(FECHAS[0]) - pd.Timedelta(days=max(PLAZOS) + 30)
    if usd.index.min() > inicio or cambio.index.min() > inicio:
        raise ValueError(f"Las series deben empezar antes del {inicio:%d/%m/%Y}")
    dias = pd.date_range(inicio, pd.Timestamp(FECHAS[-1]))
    tabla = pd.DataFrame({"brent_usd": usd, "usd_por_eur": cambio})
    # Fines de semana y festivos: se mantiene la última cotización publicada.
    tabla = tabla.reindex(tabla.index.union(dias)).ffill().reindex(dias)
    tabla["brent_eur"] = tabla.brent_usd / tabla.usd_por_eur
    conocido = tabla.shift(RETRASO)
    ultima_real = min(usd.index.max(), cambio.index.max())
    return conocido, ultima_real


def matriz_brent(conocido):
    """Variables del Brent para cada fecha de FECHAS (filas) en el orden de VARIABLES_BRENT."""
    b = conocido["brent_eur"]
    columnas = {"brent_eur": b}
    for k in PLAZOS:
        columnas[f"brent_cambio_{k}d"] = (b / b.shift(k) - 1) * 100
    columnas["brent_vs_media_28d"] = (b / b.rolling(28).mean() - 1) * 100
    tabla = pd.DataFrame(columnas).reindex(pd.DatetimeIndex(FECHAS))
    if tabla.isna().any().any():
        raise ValueError("Faltan cotizaciones del Brent dentro del periodo")
    return tabla[VARIABLES_BRENT].to_numpy(np.float32)


def muestras(precios, contexto, brent, desde, hasta, limite=None):
    """Igual que en el paso 6; si brent no es None, añade sus variables al final."""
    rng = np.random.default_rng(SEMILLA)
    for t, fecha in enumerate(FECHAS[:-7]):
        if not np.datetime64(desde) <= fecha + 7 <= np.datetime64(hasta):
            continue
        i = np.flatnonzero(np.isfinite(precios[t]) & np.isfinite(precios[t + 7]))
        if limite and len(i) > limite:
            i = rng.choice(i, limite, replace=False)
        if len(i):
            x = variables(precios, contexto, t, i)
            if brent is not None:
                x = np.hstack([x, np.tile(brent[t], (len(i), 1))])
            yield t, i, x, (precios[t + 7, i] - precios[t, i]) / 10


def entrenar(precios, contexto, brent, fin, parametros):
    lotes = list(muestras(precios, contexto, brent, "2024-12-15", fin, 800))
    modelo = HistGradientBoostingRegressor(loss="absolute_error", learning_rate=0.07, max_iter=100,
                                           early_stopping=False, random_state=SEMILLA, **parametros)
    return modelo.fit(np.concatenate([x for _, _, x, _ in lotes]), np.concatenate([y for _, _, _, y in lotes]))


def validar(precios, contexto, brent, nombre):
    filas = []
    for parametros in CANDIDATOS:
        modelo = entrenar(precios, contexto, brent, "2026-06-23", parametros)
        pares = [(modelo.predict(x), y) for _, _, x, y in muestras(precios, contexto, brent, "2026-07-01", "2026-08-31")]
        pred, real = [np.concatenate(a) for a in zip(*pares)]
        for peso in PESOS:
            filas.append({"modelo": nombre, **parametros, "peso_modelo": peso, **metricas(pred * peso - real)})
    return filas


def ejecutar():
    conocido, ultima_real = brent_diario()
    conocido.dropna().to_csv(BASE / "brent_diario.csv", index_label="fecha", float_format="%.4f")
    brent = matriz_brent(conocido)
    precios, ids = panel()
    contexto = mercado(precios)

    opciones = validar(precios, contexto, None, "sin_brent") + validar(precios, contexto, brent, "con_brent")
    pd.DataFrame(opciones).to_csv(BASE / "validacion.csv", index=False)
    clave = lambda a: (a["mae"], a["rmse"])  # noqa: E731
    elegidos = {nombre: min((o for o in opciones if o["modelo"] == nombre and o["peso_modelo"] == 1), key=clave)
                for nombre in ("sin_brent", "con_brent")}
    final = min(opciones, key=clave)
    print("Mejor opción en validación:", final)

    # Prueba: se reentrena hasta el 31 de agosto y se evalúa del 8 de septiembre al 7 de diciembre.
    errores = {}
    modelos = {}
    for nombre, b in (("sin_brent", None), ("con_brent", brent)):
        parametros = {k: elegidos[nombre][k] for k in CANDIDATOS[0]}
        modelos[nombre] = entrenar(precios, contexto, b, "2026-08-31", parametros)
        tramos = []
        for t, i, x, real in muestras(precios, contexto, b, "2026-09-08", "2026-12-07"):
            tramos.append(pd.DataFrame({"fecha": str(FECHAS[t + 7]), "ideess": ids[i], "real": real,
                                        "pred": modelos[nombre].predict(x)}))
        errores[nombre] = pd.concat(tramos, ignore_index=True)
    datos = errores["sin_brent"][["fecha", "ideess", "real"]].copy()
    datos["referencia"] = -datos.real
    datos["hgb_sin_brent"] = errores["sin_brent"].pred - datos.real
    datos["hgb_con_brent"] = errores["con_brent"].pred - datos.real
    datos["estrategia_elegida"] = final["peso_modelo"] * errores[final["modelo"]].pred - datos.real
    datos["mes"] = datos.fecha.str[:7]

    metodos = ("referencia", "hgb_sin_brent", "hgb_con_brent", "estrategia_elegida")
    for nombre, grupos in [("resumen", [("total", datos)]), ("mensual", datos.groupby("mes"))]:
        filas = [{"grupo": g, "metodo": m, **metricas(d[m].to_numpy(dtype=float))} for g, d in grupos for m in metodos]
        pd.DataFrame(filas).to_csv(BASE / f"{nombre}.csv", index=False)

    joblib.dump({"modelo": modelos["con_brent"], "peso_modelo": final["peso_modelo"] if final["modelo"] == "con_brent" else 0,
                 "variables": VARIABLES + VARIABLES_BRENT, "retraso_brent_dias": RETRASO,
                 "unidad_salida": "cambio en centimos por litro"}, BASE / "modelo_brent.joblib", compress=3)
    print(f"Última cotización real disponible: {ultima_real:%d/%m/%Y}")
    print(pd.read_csv(BASE / "resumen.csv").to_string(index=False))
    print(pd.read_csv(BASE / "mensual.csv").pivot(index="grupo", columns="metodo", values="mae").round(2).to_string())


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        ejecutar()
