# Informe técnico preliminar: CMS DataDrift

**Estado:** borrador inicial para el equipo. Las secciones identificadas como pendientes deben completarse con resultados reales y evidencias reproducibles. No entregar como informe final sin revisar extensión, resultados, referencias y formato.

**Integrantes:** [completar los cuatro nombres]
**Fecha:** [completar]
**Repositorio:** https://github.com/alfonso1031/cms-datadrift

## 1. Contexto y problema

El monitoreo de calidad ayuda a identificar datos que podrían requerir revisión antes de analizarlos. CMS ha comunicado el uso de técnicas automáticas para apoyar el monitoreo de calidad del calorímetro electromagnético ECAL [1]. Este proyecto se inspira en ese problema, pero trabaja sobre un archivo educativo publicado por CERN; no accede a la telemetría del ECAL, no reproduce el modelo de CMS y no diagnostica el hardware.

El objetivo es desarrollar un proceso local y reproducible que compare dos enfoques: reglas que revisan integridad y valores de los datos, y un método estadístico que detecta diferencias entre distribuciones. Después se evaluará qué casos detecta cada enfoque, qué casos omite y cuándo da falsas alarmas.

## 2. Fuente de datos

Se utiliza `Dimuon_DoubleMu.csv`, del registro 545 de CERN Open Data [2, 3]. Contiene datos educativos derivados de eventos registrados en 2011. La masa invariante `M` y los momentos transversales `pt1` y `pt2` se expresan en GeV; `Run` y `Event` identifican el evento. CERN indica que los datos están disponibles bajo CC0 1.0 y no son adecuados para un análisis físico completo [2].

**Evidencia inicial:** descarga el 29 de noviembre de 2026; 13.935.840 bytes y 100.000 filas de datos. SHA-256: `58caa45c580f8bcf4b457281c8525a56de0e0b8eb0e0b29e86a9b655a8e64d35`. El Adler-32 `5b87a72a` coincide con el ETag recibido del servidor. La inspección registró cero claves `Run` + `Event` repetidas y cero valores ausentes, no numéricos, no finitos o negativos en `M`, `pt1` y `pt2`. Estos conteos describen únicamente las comprobaciones implementadas, no la ausencia de cualquier problema. Registrar la salida del programa y demostrar que el hash del archivo original permanece igual antes y después de ejecutar el experimento. Los datos obtenidos y su procedencia se detallan en `docs/data_provenance.md`.

## 3. Diseño experimental propuesto

La propuesta es separar la muestra, con una semilla declarada, en una referencia, una parte limpia de calibración y una parte de evaluación. Se deberán documentar los tamaños y conservar los identificadores seleccionados. Se verificará que no exista solapamiento entre referencia y evaluación; si un mismo evento aparece en varias filas, se debe evitar repartir ese evento entre conjuntos o justificar otro criterio coherente.

La referencia se usará para describir `M`, `pt1` y las proporciones iniciales de valores ausentes y registros repetidos. Con los lotes limpios de calibración se fijarán los umbrales antes de analizar casos alterados. Los lotes limpios de evaluación servirán para medir falsas alarmas.

**Evidencia pendiente:** archivo de configuración con semilla y tamaños, listado o manifiesto de registros por partición, comprobación automática de no solapamiento y repetición del proceso con resultados idénticos. No presentar el reparto aleatorio como evolución temporal del detector.

## 4. Casos de prueba controlados

A partir de lotes de evaluación se crearán copias y se conservará una etiqueta con origen, semilla, tipo, intensidad y cantidad de celdas o filas afectadas. La guía requiere por lo menos dos casos independientes para cada combinación:

| Tipo | Alteración | Intensidades |
|---|---|---|
| A | Sustituir valores de `M` por ausentes | 5 % y 15 % de filas |
| B | Añadir filas duplicadas | 10 % y 25 % de filas |
| C | Multiplicar `M` por 1,20 en una selección | 20 % y 60 % de filas |

Además, se requieren por lo menos cinco lotes limpios. Así habrá al menos 12 lotes alterados y cinco limpios. Las alteraciones son creadas por el equipo y no representan fallos observados en CMS.

**Evidencia pendiente:** manifiesto de los casos, semillas, cantidad exacta de cambios, comparación entre cada copia y su origen y comprobación de que el original no cambió. La generación de estos casos todavía no está implementada en la versión inicial.

## 5. Métodos

Las reglas revisarán el esquema, tipos, valores ausentes y no finitos, masas o momentos negativos y repeticiones de `Run` y `Event`. Para interpretar repeticiones se debe estudiar primero su presencia en la muestra original; una clave repetida no demuestra por sí sola un fallo del detector. La versión inicial ya cuenta filas y revisa estas magnitudes, aunque aún debe completar la validación de tipos de los identificadores y definir reglas de alerta calibradas.

El método estadístico propuesto comparará la distribución de `M` y la de `pt1` o `pt2` de cada lote con la referencia mediante el estadístico D de Kolmogórov–Smirnov de dos muestras [4]. El valor D expresa la máxima separación entre las distribuciones empíricas. Su umbral debe fijarse con lotes limpios de calibración y guardarse junto con el tamaño muestral. Una diferencia estadística no identifica por sí sola su causa.

Se registrará la decisión por reglas, la decisión estadística y la combinación, que dará alerta si cualquiera de las dos la produce. Cada decisión debe conservar su motivo, el valor observado y el umbral correspondiente.

**Evidencia pendiente:** parámetros de calibración elegidos antes de evaluar alteraciones; para cada lote, variable, tamaño de muestra, D, umbral, reglas activadas y decisión de los tres métodos. El detector estadístico y la combinación todavía no están implementados.

## 6. Resultados y evaluación

**Pendiente de ejecución. No existen aún resultados del experimento completo.** Completar una matriz de confusión para cada método: verdaderos positivos (casos alterados detectados), falsos positivos (casos limpios con alerta), verdaderos negativos (casos limpios sin alerta) y falsos negativos (alteraciones omitidas). Calcular, cuando sea posible, precisión = VP/(VP+FP), sensibilidad = VP/(VP+FN) y tasa de falsas alarmas = FP/(FP+VN). Informar valores no definidos cuando el denominador sea cero.

Presentar resultados globales y desglosados por tipo e intensidad. Incluir al menos dos figuras regenerables: una comparación de distribuciones y otra de los resultados de detección. Explicar al menos una alerta incorrecta o una alteración omitida si ocurre; no inventarlas si no aparecen.

**Evidencia pendiente:** CSV o JSON por caso, etiquetas verdaderas, matrices y cálculos verificables, gráficos generados mediante scripts y versiones de las bibliotecas usadas.

## 7. Pruebas y reproducibilidad

La primera versión incluye pruebas automáticas para un archivo limpio, recuento de valores problemáticos y duplicados, y errores por ruta inexistente, archivo vacío o columnas ausentes. El comando está documentado en el README. El informe JSON del archivo original contiene tamaño, hash, columnas, recuentos de calidad y número de filas.

**Evidencia adicional pendiente:** resultados automatizados de las pruebas de aceptación de particiones, porcentajes de inyección, recuento de duplicados, desplazamiento de masa, calibración, cinco controles limpios, métricas y regeneración completa. Guardar comandos, versión de Python y dependencias para que otra persona reconstruya los resultados desde la fuente pública.

## 8. Limitaciones y trabajo restante

La implementación inicial no realiza particiones, genera casos sintéticos, calibra un detector, calcula KS o métricas, ni crea gráficos. El número de casos exigido es pequeño y limita la precisión de las tasas medidas. Los resultados dependerán de la selección de lotes y umbrales; por ello deben conservarse las semillas y reportarse los errores. El análisis es de diferencias entre lotes educativos y no permite concluir que hubo fallos reales en CMS o ECAL.

Antes de la entrega se deben completar los componentes pendientes, ejecutar el experimento y reemplazar las notas de evidencia por resultados comprobables. Preparar también la demostración, las diapositivas y la defensa de los cuatro integrantes.

## Referencias

1. CERN. «CMS develops new AI algorithm to detect anomalies». https://home.cern/cms-develops-new-ai-algorithm-detect-anomalies/
2. CERN Open Data. «Datasets derived from the Run2011A … datasets», registro 545. https://opendata.cern.ch/record/545
3. CERN Open Data. `Dimuon_DoubleMu.csv`. https://opendata.cern.ch/record/545/files/Dimuon_DoubleMu.csv
4. SciPy. `scipy.stats.ks_2samp`. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html
