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

Ejecución Spark #4 del 8 de diciembre de 2026, en un servidor ubuntu-latest de GitHub, con Spark 4.3.0.

### Calidad de los datos (calidad.csv)

| Indicador | Valor |
|---|---:|
| Precios (fecha, estación y producto) | 30.207.766 |
| Días con datos | 728 |
| Estaciones distintas | 11.951 |
| Productos distintos | 21 |
| Registros sin rótulo, provincia o municipio | 0 |
| Registros sin coordenadas | 0 |
| Registros con coordenadas fuera de España | 1.719 (0,006 %) |
| Precios no numéricos | 0 |
| Gasolinas y gasóleos fuera de 0,50–3,00 €/l | 0 |
| Registros duplicados | 0 |
| Precios a más de un 30 % de la mediana del día | 53.309 (0,18 %) |

Las cifras de precios, días y estaciones coinciden con la carga en PostgreSQL del paso 4. El histórico no tiene campos vacíos, duplicados ni precios imposibles: las validaciones de historico.py y de la clave primaria de PostgreSQL ya los habrían rechazado. Los 1.719 registros con coordenadas fuera de España se excluyen del mapa de la aplicación (preparar.py y tiempo_real.py filtran por latitud y longitud).

Los precios anómalos no son necesariamente errores. En la muestra (anomalos_muestra.csv) los mayores corresponden a gasóleo B, un carburante agrícola con pocas estaciones. Por ejemplo, una estación de A Coruña lo vendía a 1,90 €/l en mayo de 2025, cuando la mediana nacional era de 1,10 €/l. Se conservan en el histórico y se señalan para revisarlos. No afectan a los modelos, que solo usan gasolina 95 E5.

### Comparación con DuckDB (comparacion.csv)

| Tabla | Filas Spark | Filas DuckDB | Filas solo en uno de los dos | Diferencia máxima en la mediana (€/l) | ¿Iguales? |
|---|---:|---:|---:|---:|---|
| Provincias por mes | 2.600 | 2.600 | 0 | 2,2·10⁻¹⁶ | Sí |
| Nacional por día | 1.456 | 1.456 | 0 | 2,2·10⁻¹⁶ | Sí |
| Marcas por mes | 650 | 650 | 0 | 2,2·10⁻¹⁶ | Sí |

El número de estaciones coincide exactamente en las tres tablas. En las medias, la diferencia máxima es de 1,7·10⁻¹³ €/l, y en los percentiles 10 y 90 de 4,4·10⁻¹⁶ €/l. Son diferencias de redondeo en coma flotante, por debajo de la tolerancia fijada (10⁻⁹). Spark y DuckDB eligen las mismas 12 marcas principales.

### Tiempos (tiempos.csv)

| Tarea | Segundos |
|---|---:|
| Spark: revisión de calidad (incluye un cruce de 30 millones de filas con las medianas diarias) | 83,0 |
| Spark: agregación por provincias | 10,0 |
| Spark: agregación nacional | 4,7 |
| Spark: agregación por marcas | 9,9 |
| Spark: total, con lectura | 110,9 |
| DuckDB: agregación por provincias | 1,1 |

DuckDB se ejecutó después de Spark, con los archivos ya en la caché del sistema operativo. Por eso la comparación de tiempos es orientativa.

## Conclusión

La revisión con Spark confirma que el histórico está limpio: no hay campos vacíos, duplicados ni precios imposibles, y solo un 0,18 % de precios se aleja mucho de la mediana del día. Spark y DuckDB producen los mismos resultados por días, provincias y marcas. Con este volumen y una sola máquina, DuckDB es unas diez veces más rápido, porque Spark tiene que arrancar la máquina virtual de Java y planificar tareas distribuidas. La ventaja de Spark aparece cuando los datos no caben en un solo equipo y el trabajo se reparte en un clúster. Como el mismo código funciona con Spark, el proceso podría escalar a más datos (más años, más carburantes o actualizaciones horarias) sin cambiar la lógica. Para el volumen actual se mantiene DuckDB en la preparación de los datos de la aplicación.

## Reproducción

Desde la pestaña Actions del repositorio: flujo «Spark» → «Run workflow». Los resultados se descargan desde el resumen de la ejecución, en el artefacto «resultados-spark».

En Linux o macOS, con Java 17 y desde la carpeta GasoPredict:

    python -m pip install -r paso_9/requirements.txt
    python paso_9/spark.py

Archivos que genera: calidad.csv, anomalos_muestra.csv, provincias_spark.csv, nacional_spark.csv, marcas_spark.csv, comparacion.csv y tiempos.csv.
