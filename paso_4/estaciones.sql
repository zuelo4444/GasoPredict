SELECT ideess, count(DISTINCT fecha) AS dias_con_precio,
       min(fecha) AS primer_precio, max(fecha) AS ultimo_precio,
       count(DISTINCT fecha) FILTER (WHERE tipo_venta='P' AND carburante='Gasolina 95 E5') AS dias_g95_publica
FROM precios
WHERE fecha BETWEEN date '2024-12-08' AND date '2026-12-07'
GROUP BY ideess ORDER BY ideess;
