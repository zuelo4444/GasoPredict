# GasoPredict · Procesamiento con Apache Spark

## Objetivo

La propuesta preveía preparar los datos con PySpark: unificar formatos, revisar registros incompletos, identificar precios incorrectos y organizar la información por días, provincias y marcas. spark.py hace las tres cosas sobre el histórico completo:

1. **Unificar formatos.** El Parquet guarda todo como texto. La fecha pasa a tipo fecha, las coordenadas y el precio a número, y el rótulo a mayúsculas sin espacios sobrantes.
2. **Revisar la calidad** de los 30 millones de registros (calidad.csv): campos vacíos, coordenadas vacías o fuera de España, registros duplicados (misma fecha, estación y producto), gasolinas y gasóleos fuera de 0,50–3,00 €/l y precios que se alejan más de un 30 % de la mediana nacional de ese día y producto. Las 25 desviaciones mayores se guardan en anomalos_muestra.csv.
3. **Agregar por días, provincias y marcas** y comprobar que el resultado coincide con el que generó DuckDB en el paso 7:

- La mediana y la media mensual por provincia y carburante, y el número de estaciones distintas (paso_7/tableau/provincias_mensual.csv).
- La mediana y los percentiles 10 y 90 diarios nacionales (paso_7/datos/nacional.csv).
- La mediana y la media mensual de las 12 marcas con más estaciones (paso_7/tableau/marcas_mensual.csv).

Se usan la gasolina 95 E5 y el gasóleo A de venta pública. La mediana se calcula con percentile(), la función exacta de Spark, que interpola igual que quantile_cont de DuckDB.

## Dónde se ejecuta

En Windows, Spark necesita los binarios nativos de Hadoop (winutils.exe y hadoop.dll) para acceder a archivos locales. Sin ellos falla con UnsatisfiedLinkError en NativeIO$Windows.access0. Para no instalar binarios de terceros sin versión oficial, el proceso se ejecuta en Linux con GitHub Actions (.github/workflows/spark.yml). El flujo instala Java 17 (Temurin), Python 3.12, PySpark, DuckDB y pandas. Después ejecuta spark.py sobre el Parquet del repositorio y guarda los CSV como artefacto descargable. Se lanza en cada envío que modifica paso_9 o el propio flujo, y también a mano desde la pestaña Actions («Run workflow»).

Spark se ejecuta en modo local con dos núcleos (local[2]) y 4 GB de memoria para el driver. Se desactiva el «broadcast join» (spark.sql.autoBroadcastJoinThreshold = -1): con 2 GB y el cruce por defecto, la detección de precios anómalos se quedaba sin memoria.

## Resultados

Ejecución Spark #1 del 8 de diciembre de 2026, en un servidor ubuntu-latest de GitHub, con Spark 4.3.0:

- Spark leyó 30.207.766 precios del Parquet, la misma cifra que la carga en PostgreSQL del paso 4.

| Tabla | Filas Spark | Filas DuckDB | Filas solo en uno de los dos | Diferencia máxima en la mediana (€/l) | ¿Iguales? |
|---|---:|---:|---:|---:|---|
| Provincias por mes | 2.600 | 2.600 | 0 | 2,2·10⁻¹⁶ | Sí |
| Nacional por día | 1.456 | 1.456 | 0 | 2,2·10⁻¹⁶ | Sí |

El número de estaciones coincide exactamente. En la media mensual, la diferencia máxima es de 6,6·10⁻¹⁴ €/l, y en los percentiles 10 y 90 de 4,4·10⁻¹⁶ €/l. Son diferencias de redondeo en coma flotante, por debajo de la tolerancia fijada (10⁻⁹).

| Tarea en la misma máquina | Tiempo |
|---|---:|
| Spark: agregación por provincias | 19,4 s |
| Spark: lectura, conteo y las dos agregaciones | 32,1 s |
| DuckDB: agregación por provincias | 1,8 s |

DuckDB se ejecutó después de Spark, con los archivos ya en la caché del sistema operativo. Por eso la comparación de tiempos es orientativa.

## Conclusión

Spark y DuckDB producen los mismos resultados con los 30 millones de precios. Con este volumen y una sola máquina, DuckDB es unas diez veces más rápido, porque Spark tiene que arrancar la máquina virtual de Java y planificar tareas distribuidas. La ventaja de Spark aparece cuando los datos no caben en un solo equipo y el trabajo se reparte en un clúster. Como el mismo código funciona con Spark, el proceso podría escalar a más datos (más años, más carburantes o actualizaciones horarias) sin cambiar la lógica. Para el volumen actual se mantiene DuckDB en la preparación de los datos de la aplicación.

## Reproducción

Desde la pestaña Actions del repositorio: flujo «Spark» → «Run workflow». Los resultados se descargan desde el resumen de la ejecución, en el artefacto «resultados-spark».

En Linux o macOS, con Java 17 y desde la carpeta GasoPredict:

    python -m pip install -r paso_9/requirements.txt
    python paso_9/spark.py

Archivos que genera: provincias_spark.csv, nacional_spark.csv, comparacion.csv y tiempos.csv.
