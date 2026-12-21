# Generador de Calendarios Laborales

Aplicación web desarrollada en **Python** con **Streamlit** y **Google OR-Tools (CP-SAT Solver)** para generar cuadrantes de turnos anuales equilibrados, respetando restricciones legales de descanso y cobertura diaria.

El resultado es un archivo **CSV** con formato compatible directamente con la herramienta offline **Turnos Local**.

---

## Características

- **Motor matemático real (`OR-Tools`):** Evalúa todas las restricciones a la vez en lugar de generar turnos secuencialmente.
- **Formulario configurable:** Ajusta año, equipos, jornadas anuales (mín/máx), vacaciones, racha máxima de días seguidos, cobertura diaria y fechas especiales desde el panel lateral.
- **Restricciones laborales incluidas:**
  - Un único turno por equipo y día (`M`, `T`, `N`, `D`, `V`).
  - Prohibición opcional de descansos cortos (`N → M`, `N → T`, `T → M`).
  - Paradas totales y días de solo turno de mañana.
  - Objetivo de equidad para repartir de forma homogénea `M`, `T` y `N` entre todos los equipos.
- **Exportación directa:** Descarga del CSV maestro en UTF-8 y vista previa en pantalla (resumen por equipo y matriz anual).

---

## Estructura del proyecto

```text
generador-de-calendarios-laborales/
├── requirements.txt   # Dependencias (streamlit, ortools, pandas)
├── config.py          # Constantes, horarios y dataclass ReglasCuadrante
├── solver.py          # Modelo matemático de optimización con OR-Tools
├── exporters.py       # Conversión de resultados a DataFrame y CSV
├── app.py             # Interfaz web y formulario en Streamlit
└── README.md          # Documentación del proyecto