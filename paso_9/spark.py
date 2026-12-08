"""Agregaciones del cuadro de mando calculadas con Apache Spark y contrastadas con DuckDB.

Lee los 30 millones de precios del histórico Parquet (paso 4) con PySpark, calcula la mediana
mensual por provincia y la mediana diaria nacional, y compara el resultado con los CSV que
generó DuckDB en el paso 7.

Ejecutar desde la carpeta GasoPredict:  python paso_9/spark.py
En Windows, Spark necesita los binarios nativos de Hadoop (winutils.exe y hadoop.dll); por eso se
ejecuta en Linux con GitHub Actions (.github/workflows/spark.yml).
"""
import os
import sys
import time
from pathlib import Path

import duckdb
import pandas as pd

# En Windows, Spark necesita saber qué intérprete de Python usar para sus procesos.
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)
os.environ.setdefault("PYSPARK_DRIVER_PYTHON", sys.executable)

from pyspark.sql import SparkSession  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

BASE = Path(__file__).resolve().parent
RAIZ = BASE.parent
PARQUET = RAIZ / "paso_4" / "parquet"
CARBURANTES = ["Gasolina 95 E5", "Gasoleo A"]
CLAVES = {"provincias": ["mes", "provincia", "carburante"], "nacional": ["fecha", "carburante"]}
REFERENCIA = {"provincias": RAIZ / "paso_7/tableau/provincias_mensual.csv",
              "nacional": RAIZ / "paso_7/datos/nacional.csv"}
TOLERANCIA = 1e-9


def sesion():
    return (SparkSession.builder.master("local[2]").appName("GasoPredict")
            .config("spark.driver.memory", "2g")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.ui.enabled", "false")
            .getOrCreate())


def leer(spark):
    """El Parquet guarda texto; aquí se convierten la fecha y el precio."""
    return spark.read.parquet(str(PARQUET)).select(
        F.to_date("fecha").alias("fecha"), "ideess", "provincia", "carburante", "tipo_venta",
        F.col("precio_publicado").cast("double").alias("precio"))


def agregar(precios):
    """Las mismas agregaciones que paso_7/preparar.py. percentile() es exacto e interpola como quantile_cont."""
    datos = precios.where((F.col("tipo_venta") == "P") & F.col("carburante").isin(CARBURANTES))
    provincias = (datos.groupBy(F.date_format("fecha", "yyyy-MM").alias("mes"), "provincia", "carburante")
                  .agg(F.countDistinct("ideess").alias("estaciones"),
                       F.expr("percentile(precio, 0.5)").alias("mediana"),
                       F.avg("precio").alias("media")))
    nacional = (datos.groupBy("fecha", "carburante")
                .agg(F.count("*").alias("estaciones"),
                     F.expr("percentile(precio, 0.5)").alias("mediana"),
                     F.expr("percentile(precio, 0.1)").alias("p10"),
                     F.expr("percentile(precio, 0.9)").alias("p90")))
    return {"provincias": provincias, "nacional": nacional}


def tiempo_duckdb():
    """Repite la agregación por provincias con DuckDB para comparar tiempos en la misma máquina."""
    ruta = str(PARQUET / "*.parquet").replace("'", "''")
    inicio = time.perf_counter()
    with duckdb.connect() as con:
        con.execute(f"""
            SELECT strftime(fecha::DATE, '%Y-%m') AS mes, provincia, carburante,
                   count(DISTINCT ideess), quantile_cont(precio_publicado::DOUBLE, 0.5), avg(precio_publicado::DOUBLE)
            FROM read_parquet('{ruta}')
            WHERE tipo_venta = 'P' AND carburante IN ('Gasolina 95 E5', 'Gasoleo A')
            GROUP BY ALL
        """).fetchall()
    return time.perf_counter() - inicio


def comparar(nombre, spark_df):
    """Diferencias entre el resultado de Spark y el de DuckDB para la misma tabla."""
    claves = CLAVES[nombre]
    duck = pd.read_csv(REFERENCIA[nombre], dtype={"provincia": str})
    if nombre == "nacional":
        spark_df = spark_df.assign(fecha=spark_df.fecha.astype(str))
    unidas = spark_df.merge(duck, on=claves, how="outer", suffixes=("_spark", "_duckdb"), indicator=True)
    medidas = [c for c in spark_df.columns if c not in claves]
    fila = {"tabla": nombre, "filas_spark": len(spark_df), "filas_duckdb": len(duck),
            "solo_spark": int((unidas._merge == "left_only").sum()),
            "solo_duckdb": int((unidas._merge == "right_only").sum())}
    ambas = unidas[unidas._merge == "both"]
    for m in medidas:
        fila[f"max_dif_{m}"] = float((ambas[f"{m}_spark"] - ambas[f"{m}_duckdb"]).abs().max())
    fila["iguales"] = (fila["solo_spark"] == 0 and fila["solo_duckdb"] == 0
                       and all(fila[f"max_dif_{m}"] <= TOLERANCIA for m in medidas))
    return fila


def ejecutar():
    spark = sesion()
    spark.sparkContext.setLogLevel("ERROR")
    try:
        inicio = time.perf_counter()
        precios = leer(spark)
        total = precios.count()
        print(f"Spark {spark.version}: {total:,} precios leídos del Parquet".replace(",", "."))
        tablas = {}
        tiempos = {}
        for nombre, df in agregar(precios).items():
            t0 = time.perf_counter()
            tablas[nombre] = df.toPandas()
            tiempos[nombre] = time.perf_counter() - t0
            tablas[nombre].to_csv(BASE / f"{nombre}_spark.csv", index=False)
        tiempo_total = time.perf_counter() - inicio
    finally:
        spark.stop()

    resumen = pd.DataFrame([comparar(n, t) for n, t in tablas.items()])
    resumen.to_csv(BASE / "comparacion.csv", index=False)
    duck = tiempo_duckdb()
    pd.DataFrame([{"motor": "spark_provincias", "segundos": tiempos["provincias"]},
                  {"motor": "spark_total", "segundos": tiempo_total},
                  {"motor": "duckdb_provincias", "segundos": duck}]).to_csv(BASE / "tiempos.csv", index=False)
    print(resumen.to_string(index=False))
    print(f"Tiempo Spark (provincias): {tiempos['provincias']:.1f} s · DuckDB (provincias): {duck:.1f} s · "
          f"Spark total con lectura: {tiempo_total:.1f} s")
    print("RESULTADO:", "Spark y DuckDB coinciden" if resumen.iguales.all() else "HAY DIFERENCIAS")


if __name__ == "__main__":
    ejecutar()
