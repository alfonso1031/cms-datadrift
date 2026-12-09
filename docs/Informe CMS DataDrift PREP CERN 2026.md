# CMS DataDrift

## Control de calidad y detección de cambios en datos educativos de CMS

**Programa de Preparación para Oportunidades CERN**

**Departamento de Ciencias de la Computación**

**Informe técnico — 1 de diciembre de 2026, actualizado el 9 de diciembre de 2026**

**Integrantes:** Alfonso Arroyo, Kerly Chuqui y Lady Caiza

**Repositorio:** https://github.com/alfonso1031/cms-datadrift

## Resumen

Se construyó un programa local en Python para comprobar la calidad de un archivo educativo de pares de muones publicado por CMS Open Data. El experimento separa los eventos en referencia, calibración y evaluación; genera casos sintéticos de valores ausentes, duplicados y desplazamientos de masa; y compara controles de reglas con una prueba de dos muestras de Kolmogórov–Smirnov (KS). Con la semilla 2027 se evaluaron 15 lotes limpios y 12 alterados. Las reglas detectaron los ocho casos de ausencias o duplicados; KS detectó dos cambios grandes de masa y produjo una falsa alarma limpia. La combinación detectó 10 de 12 alteraciones. El programa no analiza telemetría del detector ni demuestra fallos reales de CMS.

## 1. Contexto y objetivo

La presencia de valores ausentes, registros duplicados o cambios en las distribuciones puede dificultar la interpretación de datos científicos. El problema abordado consiste en identificar estas alteraciones y medir tanto los casos que pasan desapercibidos como las alertas falsas. CMS informó el uso de autoencoders para apoyar el monitoreo del calorímetro electromagnético ECAL durante el Run 3 [2]. Este antecedente comparte el interés por la calidad de datos; el presente trabajo aplica reglas y comparaciones estadísticas a un conjunto educativo público [1].

El objetivo fue implementar un flujo que pueda repetirse desde el CSV original y mostrar cuándo cada detector identifica, omite o alerta incorrectamente sobre cambios introducidos de forma controlada. “Drift” se usa aquí para describir diferencias entre lotes aleatorios; el conjunto no constituye una serie temporal del detector.

## 2. Datos y procedencia

Se descargó `Dimuon_DoubleMu.csv` desde el registro 545 de CERN Open Data [1]. El registro describe muestras derivadas de datos de CMS de 2011 para educación y divulgación, e indica que no son adecuadas para un análisis físico completo. El CSV tiene 100.000 filas, 13.935.840 bytes y 21 columnas; se revisaron principalmente `Run`, `Event`, `M`, `pt1` y `pt2`.

La descarga local tiene SHA-256 `58caa45c580f8bcf4b457281c8525a56de0e0b8eb0e0b29e86a9b655a8e64d35`. La inspección inicial encontró cero identificadores repetidos por `Run` + `Event` y cero valores ausentes, no numéricos, no finitos o negativos en `M`, `pt1` y `pt2`. Estos conteos describen las reglas implementadas y no prueban que todos los posibles problemas estén ausentes. El archivo original permanece fuera de Git y se monta en modo de solo lectura durante la ejecución.

<!-- pagebreak -->

## 3. Diseño experimental

El CSV se dividió por grupos completos de `Run` + `Event`, con semilla fija 2027, en 40.000 filas de referencia, 30.000 de calibración y 30.000 de evaluación. No hubo solapamiento de identificadores entre particiones. Se formaron 15 lotes de calibración y 15 lotes de evaluación, cada uno de 2.000 filas. Los lotes limpios de evaluación se conservaron como controles; 12 lotes distintos también sirvieron como origen de copias alteradas.

La referencia contiene cero duplicados y cero faltantes en `M`, `pt1` y `pt2`. Su mediana de `M` es 12,40695 GeV y la de `pt1` es 6,91945 GeV. Conteos, proporciones, mínimos, máximos y cuartiles quedan registrados en `reference_statistics.json` junto al hash del origen.

Cada escenario se repitió dos veces usando lotes y semillas distintos. Las etiquetas registran el lote de origen, tipo, intensidad, semilla y cantidad modificada. El generador escribe copias separadas y no cambia el original.

| Cambio sintético | Niveles | Modificación por lote de 2.000 filas |
|---|---|---|
| Valores ausentes en `M` | 5 % y 15 % | 100 o 300 celdas vaciadas |
| Filas duplicadas | 10 % y 25 % | 200 o 500 filas añadidas |
| Desplazamiento de `M` | 20 % y 60 % | Multiplicar 400 o 1.200 valores por 1,20 |

El conjunto evaluado contiene 15 lotes limpios y 12 alterados: cuatro por cada tipo de cambio. La proporción de duplicados se calcula respecto a las filas originales del lote, antes de añadir copias. Los casos sintéticos representan pruebas del programa, no defectos reportados por CERN o CMS.

## 4. Métodos

### Reglas de calidad

El validador comprueba columnas obligatorias, tipos numéricos, valores ausentes o no numéricos, valores no finitos, valores negativos y repeticiones de `Run` + `Event`. Durante la evaluación, los límites de ausencias y duplicados se fijan usando la mayor tasa observada en los 15 lotes limpios de calibración. En esta ejecución ambas tasas de calibración fueron cero, por lo que cualquier ausencia o duplicado nuevo activó su regla. Las razones se guardan por caso.

### Comparación estadística

Se compararon las distribuciones de `M` y `pt1` de cada lote frente a la referencia mediante el estadístico D de KS para dos muestras [3]. D representa la mayor separación entre las distribuciones empíricas. Se usaron hasta 1.600 valores finitos por lote y variable, seleccionados de forma reproducible; el valor p no se usa como umbral ni como probabilidad de fallo del detector. Para cada variable, el umbral se fijó antes de abrir los resultados alterados como el máximo D entre los 15 lotes limpios de calibración.

Los umbrales resultantes fueron D = 0,130625 para `M` y D = 0,217 para `pt1`. Se activa una alerta estadística cuando D supera su umbral. El umbral máximo es una calibración sencilla para esta muestra; no garantiza una tasa objetivo de falsas alarmas.

### Decisión combinada y evaluación

Se guardan por separado las decisiones de reglas, KS y combinación. La combinación alerta si cualquiera de los dos métodos alerta. Las etiquetas verdaderas se mantienen en el registro de evaluación y se usan solo después de calcular las decisiones. Las métricas reportan VP, FP, VN y FN, precisión, sensibilidad y tasa de falsas alarmas.

<!-- pagebreak -->

## 5. Resultados

Se ejecutaron 14 pruebas automatizadas con `unittest` dentro de Docker. Comparan copias de prueba con sus lotes originales: verifican porcentajes de faltantes, duplicados y sus identificadores, que cada masa seleccionada se multiplique por 1,20 y que las demás filas no cambien. También verifican referencia, semillas, detección, umbrales, métricas y errores de entrada. La ejecución con el CSV educativo procesó 100.000 filas y evaluó 27 casos; las salidas están en `results/final/`.

| Método | VP | FP | VN | FN | Precisión | Sensibilidad | Falsas alarmas |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reglas | 8 | 0 | 15 | 4 | 100,0 % | 66,7 % | 0,0 % |
| KS | 3 | 1 | 14 | 9 | 75,0 % | 25,0 % | 6,7 % |
| Combinado | 10 | 1 | 14 | 2 | 90,9 % | 83,3 % | 6,7 % |

Las reglas identificaron los cuatro casos con datos ausentes y los cuatro con filas duplicadas. No identificaron los cuatro cambios de distribución porque los valores alterados seguían siendo numéricos y no negativos. KS detectó las dos repeticiones del desplazamiento de masa del 60 %, pero no detectó las dos repeticiones del 20 %. En el escenario de duplicados del 10 %, KS detectó una de dos copias; en los restantes escenarios de faltantes y duplicados no añadió alertas. La combinación detectó todos los faltantes y duplicados y los dos desplazamientos del 60 %.

| Escenario | Reglas detectadas | KS detectados | Combinado detectados |
|---|---:|---:|---:|
| Faltantes, 5 % | 2/2 | 0/2 | 2/2 |
| Faltantes, 15 % | 2/2 | 0/2 | 2/2 |
| Duplicados, 10 % | 2/2 | 1/2 | 2/2 |
| Duplicados, 25 % | 2/2 | 0/2 | 2/2 |
| Cambio de `M`, 20 % | 0/2 | 0/2 | 0/2 |
| Cambio de `M`, 60 % | 0/2 | 2/2 | 2/2 |

El método KS generó una falsa alarma en el control limpio `clean-eval-006`. En total, se produjeron una falsa alarma entre 15 controles limpios y dos alteraciones no detectadas por el método combinado. Por tipo, ambos métodos cumplen su función complementaria: las reglas son claras para problemas estructurales y KS responde a algunos cambios de distribución. Las métricas por escenario de tipo alterado no incluyen controles limpios, por lo que la tasa de falsas alarmas se informa globalmente.

![Distribución de M para referencia, control limpio y cambios sintéticos de 20 % y 60 %](../results/final/figures/distributions.png)

<!-- pagebreak -->

![Sensibilidad y tasa de falsas alarmas en los 27 lotes de evaluación](../results/final/figures/detection_metrics.png)

## 6. Discusión

La combinación elevó la sensibilidad a 83,3 % frente a 66,7 % de las reglas y 25,0 % de KS. KS produjo una falsa alarma en `clean-eval-006`; los lotes limpios mostraron variación considerable, sobre todo en `pt1`. Por eso, el umbral basado en el máximo de calibración omitió los cambios del 20 %. No se ajustó después de ver las etiquetas: cualquier cambio de umbral requiere una regla fijada de antemano y una evaluación independiente. D mide separación entre distribuciones, pero no explica la causa; cada alerta debe leerse junto con la variable y el lote.

## 7. Limitaciones y conclusión

Se evaluaron 15 lotes limpios y dos repeticiones por escenario; las tasas describen esta semilla y no generalizan a todos los datos de CMS. El umbral máximo depende de la partición y la muestra no ofrece una cronología del detector. KS compara distribuciones y no demuestra errores instrumentales.

En esta ejecución, las reglas detectaron ausencias y duplicados, KS detectó los cambios de masa mayores y la combinación logró la mayor sensibilidad, aunque omitió los cambios del 20 %. El flujo se reproduce con Docker Compose, Python 3.12.10, NumPy 2.5.5, pandas 3.1.2, SciPy 1.18.1 y Matplotlib 3.11.2. Las semillas, particiones, umbrales, resultados, métricas y figuras están en `results/final/`; los lotes se regeneran desde la fuente oficial.

Python ejecuta el programa; pandas y NumPy preparan los datos; SciPy calcula KS y Matplotlib genera los gráficos. Docker y Compose fijan el entorno y guardan los resultados en el equipo. El proyecto aporta una práctica reproducible para estudiar controles de calidad y cambios de distribución sobre datos educativos.

## Referencias

1. CERN Open Data Portal. *Datasets derived from the Run2011A SingleElectron, SingleMu, DoubleElectron, and DoubleMu primary datasets*, registro 545. https://opendata.cern.ch/record/545
2. CMS Collaboration. *CMS develops new AI algorithm to detect anomalies*. CERN, 13 de noviembre de 2024. https://home.cern/cms-develops-new-ai-algorithm-detect-anomalies/
3. SciPy. *scipy.stats.ks_2samp*. https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html
4. Python Software Foundation. *unittest — Unit testing framework*. https://docs.python.org/3/library/unittest.html
5. Docker. *Docker Compose documentation*. https://docs.docker.com/compose/
