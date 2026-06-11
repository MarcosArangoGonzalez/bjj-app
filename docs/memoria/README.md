# Memoria del TFG

Memoria del TFG **Diseño e implementación de una plataforma inteligente de
análisis y aprendizaje para Brazilian Jiu-Jitsu**, redactada sobre el modelo
oficial disponible de la FIC UDC.

## Estructura

- `memoria.tex`: documento principal y datos de portada.
- `estilo.sty`: estilo original del modelo FIC.
- `portada/`: portada, resúmenes y palabras clave.
- `contido/`: capítulos de la memoria.
- `anexos/`: trazabilidad y material adicional.
- `bibliografia/`: referencias, acrónimos y glosario.
- `imaxes/`: recursos gráficos del modelo y del documento.

## Compilación

El modelo utiliza XeLaTeX, BibTeX y los índices de glosario. La compilación
completa se realiza desde este directorio con:

```bash
latexmk -xelatex memoria.tex
```

Para eliminar los archivos auxiliares:

```bash
latexmk -c
```

## Estado

La estructura, portada, capítulos, bibliografía y anexos ya están adaptados al
TFG. Antes de la entrega deben incorporarse las figuras definitivas, cerrar la
evaluación cuantitativa pendiente y revisar los datos finales con el director.
