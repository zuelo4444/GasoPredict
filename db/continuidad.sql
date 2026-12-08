WITH resumen AS (
    SELECT ideess, count(*) AS dias_con_precio
    FROM precios
    WHERE tipo_venta = 'P' AND carburante = 'Gasolina 95 E5'
    GROUP BY ideess
)
SELECT dias_con_precio, count(*) AS estaciones
FROM resumen
GROUP BY dias_con_precio
ORDER BY dias_con_precio DESC;
