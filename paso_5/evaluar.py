"""Evalúa la persistencia a siete días sobre las fechas objetivo reservadas."""
import argparse
from datetime import date, timedelta
from pathlib import Path

import duckdb

CARPETA = Path(__file__).resolve().parent
INICIO = date(2026, 9, 8)
FIN = date(2026, 12, 7)
HORIZONTE = 7
METRICAS = """
    count(*) AS emitidas,
    count(error) AS evaluadas,
    count(*) - count(error) AS sin_precio_objetivo,
    round(avg(abs(error)), 5) AS mae_cent_l,
    round(sqrt(avg(error * error)), 5) AS rmse_cent_l,
    round(avg(error), 5) AS sesgo_cent_l,
    count(*) FILTER (WHERE error = 0) AS aciertos_exactos
"""


def evaluar(datos, salida):
    salida.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(config={"threads": 2}) as con:
        con.execute("""
            CREATE TEMP TABLE precios AS
            SELECT fecha::DATE AS fecha, ideess,
                   precio_publicado::DECIMAL(12,5) AS precio
            FROM read_parquet(?)
            WHERE carburante = 'Gasolina 95 E5' AND tipo_venta = 'P'
              AND fecha BETWEEN ? AND ?
        """, [str(datos / "*.parquet"), (INICIO - timedelta(days=HORIZONTE)).isoformat(),
              FIN.isoformat()])
        con.execute("CREATE UNIQUE INDEX estacion_fecha ON precios(ideess, fecha)")
        con.execute("""
            CREATE TEMP TABLE pares AS
            SELECT o.ideess, o.fecha AS emision, o.fecha + 7 AS objetivo,
                   (o.precio - d.precio) * 100 AS error
            FROM precios o LEFT JOIN precios d
              ON o.ideess = d.ideess AND d.fecha = o.fecha + 7
            WHERE o.fecha + 7 BETWEEN ? AND ?
        """, [INICIO, FIN])
        fechas = con.execute("SELECT count(DISTINCT objetivo) FROM pares").fetchall()[0][0]
        if fechas != (FIN - INICIO).days + 1:
            raise ValueError("Hay fechas objetivo sin predicciones emitidas")
        resumen = con.sql(f"SELECT count(DISTINCT ideess) AS estaciones_emision, "
                          f"count(DISTINCT ideess) FILTER (WHERE error IS NOT NULL) AS estaciones_evaluadas, "
                          f"{METRICAS} FROM pares")
        resumen.write_csv(str(salida / "resumen.csv"), header=True)
        for archivo, grupo in [("mensual", "strftime(objetivo, '%Y-%m') AS mes_objetivo"),
                               ("estaciones", "ideess"), ("diario", "objetivo")]:
            con.sql(f"SELECT {grupo}, {METRICAS} FROM pares GROUP BY 1 ORDER BY 1").write_csv(
                str(salida / f"{archivo}.csv"), header=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=CARPETA.parent / "paso_4" / "parquet")
    parser.add_argument("--salida", type=Path, default=CARPETA)
    args = parser.parse_args()
    evaluar(args.datos, args.salida)
