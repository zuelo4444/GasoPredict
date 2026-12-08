# GasoPredict · ¿Mejora la previsión con el precio del Brent?

## Pregunta

En la revisión de la propuesta, el tutor señaló que el precio de los carburantes reacciona con retraso a las cotizaciones del crudo. Este paso comprueba si añadir el Brent al modelo del paso 6 reduce el error de la previsión de gasolina 95 E5 a siete días.

## Datos

| Archivo | Serie | Fuente |
|---|---|---|
| datos/DCOILBRENTEU.csv | Brent europeo, dólares por barril, diario | FRED (Banco de la Reserva Federal de San Luis), serie DCOILBRENTEU, procedente de la EIA de EE. UU. |
| datos/DEXUSEU.csv | Dólares por euro, diario | FRED, serie DEXUSEU, procedente de la Reserva Federal |

Los dos CSV se descargaron el 8 de diciembre de 2026 desde https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU y ?id=DEXUSEU. FRED rechaza descargas que no vienen de un navegador, así que se bajaron con el navegador. La última cotización disponible ese día era del 23 de noviembre de 2026.

El Brent se convierte a euros por barril dividiendo por el tipo de cambio. Los fines de semana y festivos repiten la última cotización publicada. Para cada fecha de emisión se usa la cotización del día anterior. Del 24 de noviembre al 7 de diciembre se repite la del 23 de noviembre, porque es la última que se conocía al descargar los datos.

## Variables añadidas

Se añaden cinco variables a las 27 del paso 6, iguales para todas las estaciones en una misma fecha:

- brent_eur: Brent en euros por barril.
- brent_cambio_7d, brent_cambio_14d y brent_cambio_28d: variación porcentual en 7, 14 y 28 días.
- brent_vs_media_28d: diferencia porcentual respecto a la media de los últimos 28 días.

## Diseño

Se repite exactamente el diseño del paso 6: las mismas fechas, la misma semilla, el mismo muestreo de hasta 800 pares por día y los mismos ajustes candidatos (7 o 15 hojas) y pesos (0, 0,5 y 1). Se entrenan dos versiones, sin Brent y con Brent. En validación (fechas objetivo del 1 de julio al 31 de agosto de 2026) se elige, para cada versión, el número de hojas con peso 1. La estrategia final es la combinación de versión, hojas y peso con menor MAE en validación. Después se reentrena hasta el 31 de agosto y se evalúa del 8 de septiembre al 7 de diciembre de 2026.

## Resultados

Validación, 673.553 pares: la mejor opción fue el modelo con Brent, 7 hojas y peso 0,5, con un MAE de 3,72 céntimos/l. La referencia (último precio conocido) tuvo 3,93.

Prueba, 988.827 pares, en céntimos por litro:

| Método | MAE | RMSE | Sesgo |
|---|---|---|---|
| Referencia | 4,77 | 6,64 | 2,59 |
| HGB sin Brent | 5,54 | 7,46 | 3,64 |
| HGB con Brent | 5,31 | 7,19 | 3,40 |
| Estrategia elegida (con Brent, peso 0,5) | 4,96 | 6,77 | 2,99 |

MAE por mes de la fecha objetivo:

| Mes | Referencia | Sin Brent | Con Brent | Estrategia elegida |
|---|---|---|---|---|
| Septiembre | 4,03 | 3,91 | 3,48 | 3,57 |
| Octubre | 4,94 | 4,79 | 4,62 | 4,73 |
| Noviembre | 5,44 | 6,83 | 6,70 | 6,06 |
| 1 a 7 de diciembre | 3,51 | 8,70 | 8,40 | 5,92 |

## Conclusiones

- Añadir el Brent reduce el MAE del regresor de 5,54 a 5,31 céntimos/l y lo mejora en los cuatro meses de prueba.
- La estrategia elegida en validación mejora a la referencia en septiembre y octubre, pero empeora en noviembre y diciembre. En el conjunto de la prueba su MAE es 4,96 frente a 4,77.
- El sesgo positivo indica que, en la prueba, los modelos estimaron precios más altos que los observados. Noviembre y diciembre fueron meses de bajada de la gasolina que el entrenamiento no recogía.
- Las cotizaciones de FRED llegan con unas dos semanas de retraso. Las previsiones de diciembre usaron un Brent de finales de noviembre. En servicio haría falta una fuente diaria del Brent sin ese retraso.

Por estas razones, la aplicación mantiene como previsión operativa el último precio conocido (paso 6).

## Reproducción

Con el entorno del paso 6 y desde la carpeta GasoPredict:

    python paso_8/brent.py

Archivos que genera:

- validacion.csv: las 12 combinaciones evaluadas en validación.
- resumen.csv y mensual.csv: MAE, RMSE y sesgo en la prueba.
- brent_diario.csv: Brent en dólares y en euros y tipo de cambio por día, tal como se conocía en cada fecha.
- modelo_brent.joblib: el regresor con Brent entrenado hasta el 31 de agosto.
