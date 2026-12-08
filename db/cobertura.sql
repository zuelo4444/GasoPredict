SELECT fecha, count(*) AS precios,
       count(DISTINCT ideess) AS estaciones_con_precio,
       count(*) FILTER (WHERE tipo_venta = 'P' AND carburante = 'Gasolina 95 E5')
           AS estaciones_publicas_g95,
       count(*) FILTER (WHERE precio_publicado IS NULL) AS precios_nulos
FROM precios
GROUP BY fecha
ORDER BY fecha;
