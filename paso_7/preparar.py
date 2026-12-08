"""Prepara los datos de la aplicación web y del cuadro de mando de Tableau.

Lee el histórico Parquet del paso 4 y el modelo del paso 6. Genera archivos
pequeños que la aplicación puede cargar sin PostgreSQL ni DuckDB.
"""
import json
import sys
from pathlib import Path

import duckdb
import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

BASE = Path(__file__).resolve().parent
RAIZ = BASE.parent
sys.path.insert(0, str(RAIZ / "paso_6"))
from entrenar import FECHAS, mercado, panel, variables  # noqa: E402

DATOS = BASE / "datos"
TABLEAU = BASE / "tableau"
DIAS_SERIE = 90
MARCAS_TABLEAU = 12
# Límites aproximados de España, Canarias incluida.
LATITUD = (27.5, 44.0)
LONGITUD = (-18.5, 4.5)
CARBURANTES_TABLEAU = ("Gasolina 95 E5", "Gasoleo A")


def conectar():
    ruta = str(RAIZ / "paso_4/parquet/*.parquet").replace("'", "''")
    con = duckdb.connect(config={"threads": 2})
    # El Parquet guarda texto; aquí se convierten fecha, coordenadas y precio.
    con.execute(f"""
        CREATE VIEW p AS
        SELECT fecha::DATE AS fecha, ideess,
               upper(trim(rotulo)) AS rotulo, provincia, municipio,
               TRY_CAST(latitud AS DOUBLE) AS latitud,
               TRY_CAST(longitud AS DOUBLE) AS longitud,
               tipo_venta, carburante,
               precio_publicado::DOUBLE AS precio
        FROM read_parquet('{ruta}')
    """)
    return con


def estaciones(con, dia):
    """Fotografía del último día: estaciones públicas con coordenadas válidas."""
    return con.execute("""
        SELECT ideess, rotulo, provincia, municipio, latitud, longitud, carburante, precio
        FROM p
        WHERE fecha = ? AND tipo_venta = 'P'
          AND (carburante LIKE 'Gasolina%' OR carburante LIKE 'Gasoleo%' OR carburante LIKE 'Gasóleo%')
          AND latitud BETWEEN ? AND ? AND longitud BETWEEN ? AND ?
        ORDER BY ideess, carburante
    """, [dia, *LATITUD, *LONGITUD]).df()


def serie_g95(con, dia):
    return con.execute("""
        SELECT fecha, ideess, precio FROM p
        WHERE carburante = 'Gasolina 95 E5' AND tipo_venta = 'P'
          AND fecha > ?::DATE - ?::INTEGER AND fecha <= ?
        ORDER BY ideess, fecha
    """, [dia, DIAS_SERIE, dia]).df()


def nacional(con):
    return con.execute("""
        SELECT fecha, carburante, count(*) AS estaciones,
               quantile_cont(precio, 0.5) AS mediana,
               quantile_cont(precio, 0.1) AS p10,
               quantile_cont(precio, 0.9) AS p90
        FROM p
        WHERE tipo_venta = 'P' AND carburante IN (SELECT unnest(?))
        GROUP BY ALL ORDER BY fecha, carburante
    """, [list(CARBURANTES_TABLEAU)]).df()


def provincias_mensual(con):
    return con.execute("""
        SELECT strftime(fecha, '%Y-%m') AS mes, provincia, carburante,
               count(DISTINCT ideess) AS estaciones,
               quantile_cont(precio, 0.5) AS mediana, avg(precio) AS media
        FROM p
        WHERE tipo_venta = 'P' AND carburante IN (SELECT unnest(?))
        GROUP BY ALL ORDER BY mes, provincia, carburante
    """, [list(CARBURANTES_TABLEAU)]).df()


def marcas_mensual(con, dia):
    """Las marcas con más estaciones el último día; el resto se agrupa en OTRAS."""
    principales = [r[0] for r in con.execute("""
        SELECT rotulo FROM p
        WHERE fecha = ? AND tipo_venta = 'P' AND carburante = 'Gasolina 95 E5'
        GROUP BY rotulo ORDER BY count(*) DESC LIMIT ?
    """, [dia, MARCAS_TABLEAU]).fetchall()]
    return con.execute("""
        SELECT strftime(fecha, '%Y-%m') AS mes,
               CASE WHEN rotulo IN (SELECT unnest(?)) THEN rotulo ELSE 'OTRAS' END AS marca,
               carburante, count(DISTINCT ideess) AS estaciones,
               quantile_cont(precio, 0.5) AS mediana, avg(precio) AS media
        FROM p
        WHERE tipo_venta = 'P' AND carburante IN (SELECT unnest(?))
        GROUP BY ALL ORDER BY mes, marca, carburante
    """, [principales, list(CARBURANTES_TABLEAU)]).df()


def previsiones():
    """Previsión a siete días emitida al cierre del último día del histórico."""
    precios, ids = panel()
    t = len(FECHAS) - 1
    i = np.flatnonzero(np.isfinite(precios[t]))
    paquete = joblib.load(RAIZ / "paso_6/modelo.joblib")
    x = variables(precios, mercado(precios), t, i)
    puro = paquete["modelo"].predict(x)  # cambio estimado en céntimos por litro
    hoy = precios[t, i] / 1000
    return pd.DataFrame({
        "ideess": ids[i],
        "precio_hoy": hoy,
        "prevision": hoy + paquete["peso_modelo"] * puro / 100,
        "prevision_hgb": hoy + puro / 100,
    }), paquete["peso_modelo"]


def ejecutar():
    DATOS.mkdir(exist_ok=True)
    TABLEAU.mkdir(exist_ok=True)
    dia = FECHAS[-1].astype(object)
    with conectar() as con:
        ultimo = con.execute("SELECT max(fecha) FROM p").fetchone()[0]
        if ultimo != dia:
            raise ValueError(f"El Parquet termina el {ultimo} y el modelo el {dia}")
        fotos = estaciones(con, dia)
        fotos.to_csv(DATOS / "estaciones.csv.gz", index=False)
        serie_g95(con, dia).to_csv(DATOS / "serie_g95.csv.gz", index=False)
        nacional(con).to_csv(DATOS / "nacional.csv", index=False)
        provincias_mensual(con).to_csv(TABLEAU / "provincias_mensual.csv", index=False)
        marcas_mensual(con, dia).to_csv(TABLEAU / "marcas_mensual.csv", index=False)
    fotos.to_csv(TABLEAU / "estaciones_ultimo_dia.csv", index=False)
    tabla, peso = previsiones()
    tabla.to_csv(DATOS / "previsiones.csv", index=False, float_format="%.5f")
    resumen = pd.read_csv(RAIZ / "paso_6/resumen.csv").set_index("metodo")
    meta = {
        "fecha_datos": str(dia),
        "fecha_objetivo": str(FECHAS[-1] + 7),
        "peso_modelo": float(peso),
        "mae_prueba_cent": float(resumen.loc["estrategia_elegida", "mae"]),
        "mae_prueba_hgb_cent": float(resumen.loc["hgb_puro", "mae"]),
        "carburantes": sorted(fotos.carburante.unique().tolist()),
    }
    (DATOS / "metadatos.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f"Estaciones con coordenadas: {fotos.ideess.nunique()}; previsiones: {len(tabla)}")


if __name__ == "__main__":
    with threadpool_limits(limits=2):
        ejecutar()
