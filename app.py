# ==============================================================================
# ARCHIVO: app.py
# ==============================================================================
# FUNCIONALIDAD:
#   Interfaz web en Streamlit para el Generador de Calendarios Laborales.
#   Recoge las reglas desde un formulario en el panel lateral, ejecuta el
#   motor matemático (solver.py), muestra el resumen de equidad, el calendario
#   visual en PNG por meses y la tabla anual, y permite descargar tanto el
#   CSV compatible con Turnos Local como la imagen PNG del cuadrante.
#
# ÍNDICE:
#   1. Importaciones y configuración inicial de la página
#   2. Función auxiliar para parsear listas de texto (fechas)
#   3. Barra lateral: formulario de reglas del cuadrante
#   4. Ejecución del solver y guardado del resultado en sesión
#   5. Visualización de resultados (resumen, PNG visual, matriz y descargas)
# ==============================================================================

# ------------------------------------------------------------------------------
# 1. IMPORTACIONES Y CONFIGURACIÓN INICIAL DE LA PÁGINA
# ------------------------------------------------------------------------------
import matplotlib.pyplot as plt
import streamlit as st

from config import ReglasCuadrante
from exporters import (
    dataframe_a_csv_bytes,
    generar_dataframe_maestro,
    generar_resumen_equipos,
    generar_vista_matriz,
)
from solver import resolver_cuadrante
from visualizer import figura_a_png_bytes, generar_figura_calendario

st.set_page_config(
    page_title="Generador de Calendarios Laborales",
    page_icon="📅",
    layout="wide",
)

st.title("Generador de Calendarios Laborales")
st.caption(
    "Motor matemático basado en Google OR-Tools (CP-SAT) para generar cuadrantes "
    "anuales equilibrados y compatibles con Turnos Local."
)


# ------------------------------------------------------------------------------
# 2. FUNCIÓN AUXILIAR PARA PARSEAR LISTAS DE TEXTO
# ------------------------------------------------------------------------------
def texto_a_lista(texto: str) -> list[str]:
    """Convierte un texto separado por saltos de línea en una lista limpia."""
    return [linea.strip() for linea in texto.splitlines() if linea.strip()]


# ------------------------------------------------------------------------------
# 3. BARRA LATERAL: FORMULARIO DE REGLAS DEL CUADRANTE
# ------------------------------------------------------------------------------
with st.sidebar:
    st.header("Reglas del cuadrante")

    with st.form("form_reglas"):
        anio = st.number_input("Año", min_value=2024, max_value=2035, value=2027, step=1)

        num_equipos = st.number_input(
            "Número de equipos",
            min_value=2,
            max_value=20,
            value=6,
            step=1,
            help="Genera automáticamente Equipo 1, Equipo 2, ... hasta el número indicado.",
        )

        st.subheader("Jornadas y vacaciones")
        col_j1, col_j2 = st.columns(2)
        with col_j1:
            jornadas_min = st.number_input("Jornadas mín.", 1, 365, 213)
            vacaciones_min = st.number_input("Vacaciones mín.", 0, 100, 21)
        with col_j2:
            jornadas_max = st.number_input("Jornadas máx.", 1, 365, 213)
            vacaciones_max = st.number_input("Vacaciones máx.", 0, 100, 24)

        st.subheader("Rachas consecutivas")
        col_r1, col_r2 = st.columns(2)
        with col_r1:
            min_dias_seguidos = st.number_input(
                "Días trab. mín.",
                min_value=1,
                max_value=10,
                value=3,
                help="Mínimo de días seguidos trabajando (se flexibiliza desde la fecha de ajuste).",
            )
            min_descansos_seguidos = st.number_input(
                "Descansos mín.",
                min_value=1,
                max_value=10,
                value=2,
                help="Mínimo de días seguidos de descanso/vacaciones (se flexibiliza desde la fecha de ajuste).",
            )
        with col_r2:
            max_dias_seguidos = st.number_input(
                "Días trab. máx.",
                min_value=1,
                max_value=14,
                value=6,
                help="Máximo de días consecutivos trabajando antes de descansar.",
            )

        st.subheader("Rotación biológica y ajuste")
        modo_biologico = st.checkbox(
            "Calendario biológico (M→T→N→D)",
            value=True,
            help="Obliga a seguir el orden M→T→N→D→M hasta la fecha de ajuste de fin de año.",
        )
        dia_ajuste_fin_anio = st.text_input(
            "Permitir ajustes desde (MM-DD)",
            value="12-15",
            help="A partir de este día (ej. 12-10 o 12-15) se flexibilizan las reglas para cuadrar jornadas.",
        )

        st.subheader("Cobertura diaria")
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            cob_m_min = st.number_input("Mañana mín.", 0, 10, 1)
            cob_t = st.number_input("Tarde exacta", 0, 10, 1)
        with col_c2:
            cob_m_max = st.number_input("Mañana máx.", 0, 10, 2)
            cob_n = st.number_input("Noche exacta", 0, 10, 1)

        prohibir_corto = st.checkbox(
            "Prohibir descansos cortos (N→M, N→T, T→M)",
            value=True,
        )

        st.subheader("Fechas especiales (AAAA-MM-DD)")
        paradas_texto = st.text_area(
            "Paradas totales (una por línea)",
            value=f"{anio}-01-01\n{anio}-12-25",
            height=80,
        )
        solo_manana_texto = st.text_area(
            "Solo turno de Mañana (una por línea)",
            value=f"{anio}-12-24\n{anio}-12-31",
            height=80,
        )

        tiempo_limite = st.slider(
            "Tiempo máximo de cálculo (segundos)",
            min_value=30,
            max_value=600,
            value=300,
            step=30,
            help="300 segundos = 5 minutos. Con el modo biológico activo conviene darle margen.",
        )

        boton_generar = st.form_submit_button(
            "Generar cuadrante",
            type="primary",
            use_container_width=True,
        )


# ------------------------------------------------------------------------------
# 4. EJECUCIÓN DEL SOLVER Y GUARDADO DEL RESULTADO EN SESIÓN
# ------------------------------------------------------------------------------
if boton_generar:
    lista_equipos = [f"Equipo {i}" for i in range(1, int(num_equipos) + 1)]

    if jornadas_min > jornadas_max:
        st.error("Las jornadas mínimas no pueden ser mayores que las máximas.")
    elif vacaciones_min > vacaciones_max:
        st.error("Las vacaciones mínimas no pueden ser mayores que las máximas.")
    elif min_dias_seguidos > max_dias_seguidos:
        st.error("Los días trabajados mínimos no pueden superar el máximo.")
    elif cob_m_min > cob_m_max:
        st.error("La cobertura mínima de Mañana no puede superar la máxima.")
    else:
        reglas = ReglasCuadrante(
            anio=int(anio),
            equipos=lista_equipos,
            jornadas_min=int(jornadas_min),
            jornadas_max=int(jornadas_max),
            vacaciones_min=int(vacaciones_min),
            vacaciones_max=int(vacaciones_max),
            min_dias_seguidos=int(min_dias_seguidos),
            max_dias_seguidos=int(max_dias_seguidos),
            min_descansos_seguidos=int(min_descansos_seguidos),
            cobertura_m_min=int(cob_m_min),
            cobertura_m_max=int(cob_m_max),
            cobertura_t=int(cob_t),
            cobertura_n=int(cob_n),
            prohibir_descanso_corto=bool(prohibir_corto),
            modo_biologico=bool(modo_biologico),
            dia_ajuste_fin_anio=dia_ajuste_fin_anio.strip() or "12-15",
            paradas_totales=texto_a_lista(paradas_texto),
            solo_manana=texto_a_lista(solo_manana_texto),
            tiempo_limite_seg=int(tiempo_limite),
        )

        with st.spinner("Calculando cuadrante equilibrado con OR-Tools..."):
            resultado, mensaje = resolver_cuadrante(reglas)

        if resultado is not None:
            df_maestro = generar_dataframe_maestro(resultado, lista_equipos)
            df_resumen = generar_resumen_equipos(df_maestro)
            df_matriz = generar_vista_matriz(df_maestro, lista_equipos)

            st.session_state["mensaje"] = mensaje
            st.session_state["anio"] = int(anio)
            st.session_state["equipos"] = lista_equipos
            st.session_state["df_maestro"] = df_maestro
            st.session_state["df_resumen"] = df_resumen
            st.session_state["df_matriz"] = df_matriz
        else:
            st.error(mensaje)


# ------------------------------------------------------------------------------
# 5. VISUALIZACIÓN DE RESULTADOS (RESUMEN, PNG VISUAL, MATRIZ Y DESCARGAS)
# ------------------------------------------------------------------------------
if "df_maestro" in st.session_state:
    st.success(st.session_state["mensaje"])

    anio_res = st.session_state["anio"]
    equipos_res = st.session_state["equipos"]
    df_maestro = st.session_state["df_maestro"]
    df_resumen = st.session_state["df_resumen"]
    df_matriz = st.session_state["df_matriz"]

    st.subheader("Resumen de jornadas y equidad por equipo")
    st.dataframe(df_resumen, use_container_width=True, hide_index=True)

    fig_cal = generar_figura_calendario(df_matriz, anio_res, equipos_res)
    png_bytes = figura_a_png_bytes(fig_cal)
    plt.close(fig_cal)

    col_d1, col_d2 = st.columns(2)
    with col_d1:
        st.download_button(
            label=f"Descargar CSV maestro {anio_res} (Turnos Local)",
            data=dataframe_a_csv_bytes(df_maestro),
            file_name=f"turnos_todos_{anio_res}-01-01_a_{anio_res}-12-31.csv",
            mime="text/csv",
            type="primary",
            use_container_width=True,
        )
    with col_d2:
        st.download_button(
            label=f"Descargar calendario visual {anio_res} (PNG)",
            data=png_bytes,
            file_name=f"calendario_{anio_res}_visual.png",
            mime="image/png",
            use_container_width=True,
        )

    tab_visual, tab_tabla = st.tabs(["Vista visual por meses", "Tabla calendario anual"])
    with tab_visual:
        st.image(png_bytes, use_container_width=True)
    with tab_tabla:
        st.dataframe(df_matriz, use_container_width=True, hide_index=True)
else:
    st.info(
        "Ajusta las reglas en el panel izquierdo y pulsa **Generar cuadrante** "
        "para calcular un calendario equilibrado."
    )