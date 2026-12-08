# GasoPredict · Referencia a siete días

## Diseño de la prueba

Se reservan 91 fechas objetivo, del 8 de septiembre al 7 de diciembre de 2026. La primera predicción se emite al cierre del 1 de septiembre y la última al cierre del 30 de noviembre. Se conserva el precio observado en la fecha de emisión durante siete días naturales. Solo se usan las estaciones con gasolina 95 E5 de venta pública en esa fecha. Se busca el mismo IDEESS, producto y tipo de venta exactamente siete días después. Si falta esa observación, la predicción cuenta como emitida y queda fuera de las métricas. Se incluyen estaciones con historial parcial.

Para comparar modelos, reservar las mismas fechas objetivo y estaciones. Ajustar los modelos y elegir sus hiperparámetros usando fechas anteriores al 1 de septiembre y validación temporal. Las variables de cada emisión solo pueden contener información disponible al cierre de esa fecha. La evaluación principal pondera cada par estación-fecha por igual. Si un modelo no cubre todos los pares, informar de su cobertura y volver a calcular la referencia sobre los pares comunes.

## Resultados

Se emitieron 993.771 predicciones y se comprobaron 988.827 de 11.100 estaciones. Para 4.944 emisiones faltaba un precio objetivo comparable. El MAE fue 4,76568 céntimos por litro y el RMSE 6,64369. El error firmado se define como predicción menos precio observado. El sesgo de +2,58804 céntimos por litro indica una sobreestimación media. Los resultados describen esta ventana concreta y un único carburante.

| Fechas objetivo | Pares evaluados | MAE (cént./l) | Sesgo (cént./l) |
|---|---:|---:|---:|
| 8–30 septiembre | 250.190 | 4,03 | −3,74 |
| Octubre | 335.776 | 4,94 | +4,39 |
| Noviembre | 326.283 | 5,44 | +5,40 |
| 1–7 diciembre | 76.578 | 3,51 | +3,37 |

## Reproducción

Desde la carpeta GasoPredict y con Python 3.10 o posterior:

    python -m pip install duckdb==2.0.1
    python paso_5/evaluar.py

El script lee los archivos Parquet del paso 4. resumen.csv contiene el resultado global. mensual.csv y diario.csv agrupan por fecha objetivo. estaciones.csv agrupa por IDEESS. El sesgo conserva el signo del error. El MAE promedia su magnitud y el RMSE da más peso a los fallos grandes. Las cifras de cada CSV están expresadas en céntimos por litro. La columna aciertos_exactos cuenta las ocasiones en las que los precios de emisión y objetivo coincidieron exactamente.
