# GasoPredict · Histórico y predicción de referencia

Esta entrega permite repetir un ensayo nacional con gasolina 95 E5. Requiere Python 3.9 o posterior. Todos los comandos se ejecutan desde la carpeta que contiene este documento.

## Repetir los cálculos

    python comparar_semana.py 2026-11-03

El programa compara el precio del 3 de noviembre con el precio observado entre uno y siete días después. Para cada horizonte se emparejan por IDEESS las estaciones de venta pública (P) con gasolina 95 E5 en las dos fechas. Cada estación pesa lo mismo. La muestra puede variar entre horizontes. MAE es la media de los errores absolutos. RMSE es la raíz de la media de los errores al cuadrado y da más peso a los errores grandes. Ambas métricas se muestran en céntimos por litro. Una única fecha de partida permite comprobar el método. La evaluación del modelo requerirá repetirlo en muchas fechas y reservar un periodo posterior para las pruebas.

## Obtener más días

    python historico.py 2026-11-03 2026-11-10

Las fechas son inclusivas. El descargador guarda una tabla CSV comprimida por día en historico/. Comprueba la fecha devuelta y los identificadores. Omite campos de precio vacíos y conserva una fila por estación y producto con precio informado. La escritura diaria es atómica. Si se interrumpe, repetir el comando retoma la descarga desde el primer día pendiente. Los decimales usan punto y los identificadores deben leerse como texto.

Las columnas recogen fecha, IDEESS, rótulo, provincia, municipio, latitud, longitud, tipo de venta, producto y precio tal como lo publica el Ministerio. Para la comparación en euros por litro se selecciona exclusivamente gasolina 95 E5. El identificador de estación permite seguir la misma instalación aunque cambie su rótulo. Antes de construir el mapa habrá que comprobar coordenadas y acceso público.

Fuente nacional: Ministerio para la Transición Ecológica y el Reto Demográfico. [Referencia de la API histórica](https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/help/operations/PreciosEESSTerrestresHist).

## Repetir el ejemplo de Madrid

    python piloto/evaluar.py

El CSV del piloto contiene 31 precios de gasolina 95 E5 de la estación 4669. Utiliza varias fechas de partida para una misma estación. La comparación nacional utiliza una fecha de partida y muchas estaciones. [Fuente del piloto](https://encuentratugasolinera.com/gasolineras/estaciones/4669).

## Continuación según la propuesta aprobada

El histórico objetivo cubre al menos dos años. El siguiente paso consiste en cargarlo en PostgreSQL y documentar días, estaciones, productos y valores ausentes antes de preparar los datos con PySpark y Parquet. Para comparar la referencia con HistGradientBoostingRegressor y LSTM se separarán entrenamiento y prueba por fecha. El Brent se puede ensayar como variable adicional usando únicamente cotizaciones conocidas al emitir cada predicción. Los resultados alimentarán el mapa de Streamlit/Folium y el cuadro de mando en Tableau.
