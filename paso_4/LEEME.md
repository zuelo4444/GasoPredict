# GasoPredict · Dos años de precios por estación

## Resultados

El calendario comprende 730 días entre el 8 de diciembre de 2024 y el 7 de diciembre de 2026, ambos incluidos. Hay datos oficiales en 728 días. El Ministerio documenta una parada técnica los días 21 y 22 de mayo de 2025. Estas dos jornadas figuran en el calendario como sin_datos_fuente. [Aviso del Ministerio](https://energia.serviciosmin.gob.es/shpCarburantes/). PostgreSQL contiene 30.207.766 observaciones y 11.951 identificadores de estación con al menos un precio informado. Una observación corresponde a una fecha, una estación y un producto. La base conserva todos los productos informados con precio positivo, incluidos los que tienen una unidad distinta del litro.

Entre las estaciones que publicaron gasolina 95 E5 de venta pública al menos una vez (11.325), 7.287 tienen precio en las 728 fechas con datos oficiales. Una estación puede incorporarse al registro durante el periodo u ofrecer un producto solo durante parte del mismo. Para el análisis predictivo habrá que medir la disponibilidad de datos en cada fecha de predicción. Seleccionar solo las estaciones presentes al final introduciría un sesgo de supervivencia.

## Archivos

- parquet/ contiene el histórico completo, dividido por mes natural. Diciembre de 2024 y diciembre de 2026 son meses parciales. Los datos pueden abrirse con Spark, DuckDB u otro lector de Parquet. Las columnas conservan la representación textual de la descarga para preservar identificadores y decimales. Convierte la fecha y el precio al tipo correspondiente antes de realizar cálculos.
- calendario.csv indica para cada fecha los precios, las estaciones con al menos un producto, las estaciones públicas que informan de gasolina 95 E5 y el resultado del contraste con el registro de carga.
- estaciones.csv recoge para cada IDEESS los días con algún precio, la primera y última fecha observadas y los días con gasolina 95 E5 de venta pública.
- Los dos archivos SQL reproducen los informes sobre las tablas precios y cargas de PostgreSQL.
- El paquete conserva el código de las entregas anteriores. Los informes situados fuera de paso_4 corresponden a los ensayos iniciales de ocho y quince días.

## Fuente y transformaciones

[API histórica de precios de carburantes del Ministerio](https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/help/operations/PreciosEESSTerrestresHist). Se solicitó cada fecha por separado. El descargador comprueba el estado de la respuesta, la fecha devuelta y los identificadores. Se omiten productos con precio vacío. Las coordenadas y precios cambian de coma decimal a punto para su procesamiento. Los días ausentes de una estación se conservan como ausencias. No se aplican interpolaciones ni descuentos en esta fase.

## Reproducir la carga

Desde la carpeta GasoPredict, con Python 3.10 o posterior:

    python -m pip install duckdb
    python paso_4/parquet_mensual.py restaurar

Este comando reconstruye los 728 CSV comprimidos en historico/. A continuación, con PostgreSQL preparado y DATABASE_URL configurada como indica PASO_3.md:

    python cargar_postgres.py

Para obtener otra copia desde la fuente, se puede ejecutar historico.py apuntando a una carpeta vacía. La fuente puede revisar datos históricos, por lo que esta entrega conserva la copia utilizada para los cálculos.

## Verificación

Se contrastaron los totales diarios y la cobertura por estación entre PostgreSQL y Parquet. También se reconstruyó el CSV del 3 de noviembre de 2026 y se compararon todas sus filas y columnas con el archivo diario. El ejemplo de prueba del paso 2 se puede ejecutar tras la restauración. El siguiente paso es definir la separación temporal entre entrenamiento y prueba y evaluar la regla del último precio conocido sin usar información futura.
