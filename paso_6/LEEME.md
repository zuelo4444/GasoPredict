# GasoPredict · Modelo de gasolina 95 E5 a siete días

## Pregunta y criterio de selección

¿Mejora el error absoluto medio si se corrige el precio de hoy con la variación que estima un modelo de árboles? Cada observación corresponde a una estación de venta pública en una fecha. La predicción se emite después de disponer de la fotografía nacional del cierre diario. El objetivo es el precio de esa misma estación exactamente siete días después. La comparación solo incluye pares con precio observado en ambos extremos y da el mismo peso a cada par.

## Diseño temporal

| Fase | Último precio objetivo usado al entrenar | Fechas objetivo evaluadas |
|---|---|---|
| Elección de ajustes | 23 de junio de 2026 | 1 de julio a 31 de agosto de 2026 |
| Prueba final tras reajustar el modelo | 31 de agosto de 2026 | 8 de septiembre a 7 de diciembre de 2026 |

La separación contempla los siete días de adelanto. La primera emisión de prueba es el 1 de septiembre. El entrenamiento comienza con los primeros pares disponibles del histórico. Para equilibrar el peso de los días y limitar el coste se extraen, con semilla fija, hasta 800 pares válidos por día de entrenamiento. Validación y prueba utilizan todos los pares válidos. La reserva final ya se había empleado en el paso 5 para publicar el resultado de referencia. Los ajustes del modelo se eligieron con la validación.

## Modelo

HistGradientBoostingRegressor estima el cambio en céntimos por litro. Sus entradas son el último precio de la estación, la diferencia respecto a la mediana nacional, el día de la semana y los cambios a 1, 2, 3, 7, 14 y 28 días. Para cada plazo se calculan el cambio de la estación y de la mediana nacional, y las fracciones de estaciones cuyo precio subió o bajó entre las dos fechas. Los retardos se calculan por día natural. Los huecos se conservan como valores ausentes.

Se probaron árboles de hasta 7 y 15 hojas, pérdida absoluta y 100 iteraciones. Se compararon tres pesos para la corrección del modelo: 0, 0,5 y 1. Un peso de 0 conserva el último precio conocido. Se seleccionó la combinación de menor MAE en validación y se usó el RMSE como desempate. El mejor modelo puro en validación tenía 7 hojas. En la prueba se informan por separado la referencia, ese modelo puro y la estrategia seleccionada. La incorporación del Brent se evalúa en el paso 8. La LSTM no se entrenó: queda como vía futura.

## Reproducción

Con Python 3.12, desde la carpeta GasoPredict:

    python -m pip install -r paso_6/requirements.txt
    python paso_6/entrenar.py
    python paso_6/predecir.py --fecha 2026-12-07

El paquete incluye el modelo entrenado y los resultados. Para emitir previsiones basta el último comando tras instalar las dependencias. Se puede usar una fecha de emisión entre el 1 de septiembre y el 7 de diciembre de 2026. El programa utiliza precios conocidos hasta el cierre de esa fecha.

## Cómo leer los archivos

- validacion.csv compara las seis combinaciones sobre los datos usados para elegir ajustes.
- resumen.csv, mensual.csv, diario.csv y estaciones.csv recogen MAE, RMSE y sesgo en céntimos por litro. El sesgo es el precio estimado menos el observado. La columna pares indica el número de comparaciones válidas.
- ejemplo.csv muestra la estación GALP 4669. Las columnas terminadas en eur_l son precios. Las columnas referencia, hgb_puro y estrategia_elegida son errores en céntimos por litro.
- previsiones.csv contiene las estimaciones emitidas al cierre del 7 de diciembre para el 14 de diciembre. Los resultados de prueba anteriores se evalúan contra observaciones conocidas. Las previsiones del día 14 todavía carecen de observación en este histórico.
- modelo.joblib conserva el regresor, el peso elegido, la unidad de la salida y el orden de las variables. El objeto entrenado se utiliza junto con las funciones de entrenar.py.

## Resultado de la comparación

En los 673.553 pares de validación, el MAE fue 3,93 céntimos/l para la referencia y 4,55 para el mejor modelo puro. La estrategia elegida asigna peso cero a la corrección. Sobre los 988.827 pares de prueba, el MAE de la referencia fue 4,77 y el del regresor puro 5,54. El mayor error del regresor respalda conservar por ahora el último precio como previsión operativa. Este ensayo mide el resultado de esta configuración para gasolina 95 E5 a siete días.
