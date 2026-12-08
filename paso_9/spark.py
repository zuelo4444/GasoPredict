"""Preparación de los datos con Apache Spark: calidad del histórico y agregaciones del cuadro de mando.

Lee los 30 millones de precios del histórico Parquet (paso 4) con PySpark y:
1. Revisa la calidad de los datos: campos vacíos, coordenadas no válidas, registros duplicados,
   precios fuera de rango y precios anómalos respecto a la mediana del día.
2. Calcula las agregaciones del cuadro de mando por días, provincias y marcas.
3. Comprueba que las agregaciones coinciden con las que generó DuckDB en el paso 7.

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
MARCAS = 12
CLAVES = {"provincias": ["mes", "provincia", "carburante"], "nacional": ["fecha", "carburante"],
          "marcas": ["mes", "marca", "carburante"]}
REFERENCIA = {"provincias": RAIZ / "paso_7/tableau/provincias_mensual.csv",
              "nacional": RAIZ / "paso_7/datos/nacional.csv",
              "marcas": RAIZ / "paso_7/tableau/marcas_mensual.csv"}
TOLERANCIA = 1e-9
# Criterios de calidad para gasolinas y gasóleos (euros por litro).
PRECIO_MIN, PRECIO_MAX = 0.5, 3.0
DESVIACION_MAX = 0.30  # 30 % por encima o por debajo de la mediana nacional del día
LATITUD = (27.5, 44.0)
LONGITUD = (-18.5, 4.5)


def sesion():
    return (SparkSession.builder.master("local[2]").appName("GasoPredict")
            .config("spark.driver.memory", "4g")
            # Sin «broadcast join»: el cruce de cada precio con la mediana de su día se hace
            # ordenando ambas tablas (sort-merge join), que necesita menos memoria.
            .config("spark.sql.autoBroadcastJoinThreshold", "-1")
            .config("spark.sql.session.timeZone", "UTC")
            .config("spark.ui.enabled", "false")
            .getOrCreate())


def leer(spark):
    """El Parquet guarda texto; aquí se unifican los tipos de fecha, coordenadas y precio."""
    return spark.read.parquet(str(PARQUET)).select(
        F.to_date("fecha").alias("fecha"), "ideess",
        F.upper(F.trim("rotulo")).alias("rotulo"), "provincia", "municipio",
        F.col("latitud").cast("double").alias("latitud"),
        F.col("longitud").cast("double").alias("longitud"),
        "tipo_venta", "carburante",
        F.col("precio_publicado").cast("double").alias("precio"))


def vacio(columna):
    return F.col(columna).isNull() | (F.trim(F.col(columna).cast("string")) == "")


def calidad(precios):
    """Indicadores de calidad del histórico completo, todos los productos incluidos."""
    liquido = F.col("carburante").startswith("Gasolina") | F.col("carburante").startswith("Gasoleo")
    fuera_espana = ~(F.col("latitud").between(*LATITUD) & F.col("longitud").between(*LONGITUD))
    fila = precios.agg(
        F.count("*").alias("precios"),
        F.countDistinct("fecha").alias("dias"),
        F.countDistinct("ideess").alias("estaciones"),
        F.countDistinct("carburante").alias("productos"),
        F.sum(vacio("rotulo").cast("int")).alias("sin_rotulo"),
        F.sum(vacio("provincia").cast("int")).alias("sin_provincia"),
        F.sum(vacio("municipio").cast("int")).alias("sin_municipio"),
        F.sum((F.col("latitud").isNull() | F.col("longitud").isNull()).cast("int")).alias("coordenadas_vacias"),
        F.sum((F.col("latitud").isNotNull() & F.col("longitud").isNotNull() & fuera_espana).cast("int"))
         .alias("coordenadas_fuera_de_espana"),
        F.sum(F.col("precio").isNull().cast("int")).alias("precio_no_numerico"),
        F.sum((liquido & ~F.col("precio").between(PRECIO_MIN, PRECIO_MAX)).cast("int"))
         .alias(f"gasolina_gasoleo_fuera_de_{PRECIO_MIN}_{PRECIO_MAX}_eur"),
    ).first().asDict()
    duplicados = (precios.groupBy("fecha", "ideess", "carburante").count()
                  .where("count > 1").agg(F.coalesce(F.sum(F.col("count") - 1), F.lit(0))).first()[0])
    fila["registros_duplicados"] = int(duplicados)

    # Precios anómalos: muy alejados de la mediana nacional de ese día y producto (venta pública).
    publicos = precios.where((F.col("tipo_venta") == "P") & liquido)
    medianas = publicos.groupBy("fecha", "carburante").agg(F.expr("percentile(precio, 0.5)").alias("mediana_dia"))
    anomalos = (publicos.join(medianas, ["fecha", "carburante"])
                .withColumn("desviacion", F.col("precio") / F.col("mediana_dia") - 1)
                .where(F.abs("desviacion") > DESVIACION_MAX))
    fila[f"anomalos_mas_de_{int(DESVIACION_MAX * 100)}pct_de_la_mediana"] = anomalos.count()
    muestra = (anomalos.orderBy(F.abs("desviacion").desc(), "fecha", "ideess")
               .select("fecha", "ideess", "rotulo", "provincia", "carburante", "precio", "mediana_dia", "desviacion")
               .limit(25).toPandas())
    tabla = pd.DataFrame({"indicador": list(fila), "valor": list(fila.values())})
    return tabla, muestra


def agregar(precios):
    """Las mismas agregaciones que paso_7/preparar.py. percentile() es exacto e interpola como quantile_cont."""
    datos = precios.where((F.col("tipo_venta") == "P") & F.col("carburante").isin(CARBURANTES))
    mes = F.date_format("fecha", "yyyy-MM").alias("mes")
    provincias = (datos.groupBy(mes, "provincia", "carburante")
                  .agg(F.countDistinct("ideess").alias("estaciones"),
                       F.expr("percentile(precio, 0.5)").alias("mediana"),
                       F.avg("precio").alias("media")))
    nacional = (datos.groupBy("fecha", "carburante")
                .agg(F.count("*").alias("estaciones"),
                     F.expr("percentile(precio, 0.5)").alias("mediana"),
                     F.expr("percentile(precio, 0.1)").alias("p10"),
                     F.expr("percentile(precio, 0.9)").alias("p90")))
    # Marcas: las 12 con más estaciones de gasolina 95 E5 el último día; el resto se agrupa en OTRAS.
    ultimo = datos.agg(F.max("fecha")).first()[0]
    principales = [r.rotulo for r in (
        datos.where((F.col("fecha") == F.lit(ultimo)) & (F.col("carburante") == "Gasolina 95 E5"))
        .groupBy("rotulo").count().orderBy(F.desc("count"), "rotulo").limit(MARCAS).collect())]
    marca = F.when(F.col("rotulo").isin(principales), F.col("rotulo")).otherwise(F.lit("OTRAS")).alias("marca")
    marcas = (datos.groupBy(mes, marca, "carburante")
              .agg(F.countDistinct("ideess").alias("estaciones"),
                   F.expr("percentile(precio, 0.5)").alias("mediana"),
                   F.avg("precio").alias("media")))
    return {"provincias": provincias, "nacional": nacional, "marcas": marcas}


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
    duck = pd.read_csv(REFERENCIA[nombre], dtype={"provincia": str, "marca": str})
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
        t0 = time.perf_counter()
        indicadores, anomalos = calidad(precios)
        tiempo_calidad = time.perf_counter() - t0
        indicadores.to_csv(BASE / "calidad.csv", index=False)
        anomalos.to_csv(BASE / "anomalos_muestra.csv", index=False)
        tablas, tiempos = {}, {}
        for nombre, df in agregar(precios).items():
            t0 = time.perf_counter()
            tablas[nombre] = df.toPandas()
            tiempos[nombre] = time.perf_counter() - t0
            tablas[nombre].to_csv(BASE / f"{nombre}_spark.csv", index=False)
        tiempo_total = time.perf_counter() - inicio
        version = spark.version
    finally:
        spark.stop()

    resumen = pd.DataFrame([comparar(n, t) for n, t in tablas.items()])
    resumen.to_csv(BASE / "comparacion.csv", index=False)
    duck = tiempo_duckdb()
    pd.DataFrame([{"tarea": "spark_calidad", "segundos": tiempo_calidad},
                  *[{"tarea": f"spark_{n}", "segundos": s} for n, s in tiempos.items()],
                  {"tarea": "spark_total", "segundos": tiempo_total},
                  {"tarea": "duckdb_provincias", "segundos": duck}]).to_csv(BASE / "tiempos.csv", index=False)

    print(f"Spark {version}")
    print("\nCALIDAD DE LOS DATOS")
    print(indicadores.to_string(index=False))
    print("\nPRECIOS MÁS ANÓMALOS (muestra)")
    print(anomalos.head(10).to_string(index=False))
    print("\nCOMPARACIÓN CON DUCKDB")
    print(resumen.to_string(index=False))
    print("\nTIEMPOS (s)")
    print(pd.read_csv(BASE / "tiempos.csv").to_string(index=False))
    print("\nRESULTADO:", "Spark y DuckDB coinciden" if resumen.iguales.all() else "HAY DIFERENCIAS")


if __name__ == "__main__":
    ejecutar()
