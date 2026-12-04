"""
Módulo del Analizador Académico (POO + Integración Multiparadigma).
Encapsula la lógica de negocio, delega en transformaciones puras
y genera estructuras de datos listas para la API y Angular.
Soporta Segmentación Temporal por Semestre / Periodo Académico.
"""

import io
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
import pandas as pd

from app.analytics.functional_pipeline import (
    clean_academic_dataframe,
    calculate_z_score_vectorized,
    calculate_pearson_correlation,
    calculate_linear_regression_line,
    classify_risk,
    categorize_tier_by_percentile,
    compute_weighted_student_averages,
)
from app.schemas.analytics import (
    KPISummary,
    CorrelacionResponse,
    ScatterPoint,
    DesaprobadosPorCurso,
    StudentRankingItem,
    RiskStudentItem,
    SemesterEvolutionItem,
)


class AnalizadorAcademico:
    """
    Clase central que implementa el Criterio 1 (Multiparadigma) y Criterio 3 (Pandas/NumPy).
    Encapsula el DataFrame procesado y expone métodos analíticos de alto nivel.
    """

    def __init__(self, raw_df: pd.DataFrame, periodo: Optional[str] = None):
        # Inmutabilidad: la clase mantiene un DataFrame limpio y validado
        self._df = clean_academic_dataframe(raw_df)
        self._periodo = periodo or "Todos los Periodos"
        
    def exportar_excel_ejecutivo(self) -> io.BytesIO:
        """
        Genera el reporte ejecutivo multi-hoja reutilizando los métodos analíticos
        de la instancia para garantizar consistencia total con el dashboard.
        """
        output = io.BytesIO()

        kpis = self.generar_kpis()
        correlacion = self.analizar_correlacion_asistencia()
        cursos = self.obtener_desaprobados_por_curso()
        riesgo = self.detectar_estudiantes_en_riesgo()
        ranking = self.generar_ranking()

        # Hoja 1: Resumen Ejecutivo + Pearson
        resumen_df = pd.DataFrame([
            {"Indicador Clave (KPI)": "Periodo Académico", "Valor": kpis.periodo_seleccionado},
            {"Indicador Clave (KPI)": "Total de Estudiantes", "Valor": kpis.total_estudiantes},
            {"Indicador Clave (KPI)": "Total de Cursos", "Valor": kpis.total_cursos},
            {"Indicador Clave (KPI)": "Total de Matrículas", "Valor": len(self._df)},
            {"Indicador Clave (KPI)": "Promedio General", "Valor": kpis.promedio_general},
            {"Indicador Clave (KPI)": "Tasa de Aprobación (>= 10.5)", "Valor": f"{kpis.tasa_aprobacion_global}%"},
            {"Indicador Clave (KPI)": "Correlación Asistencia-Nota (r)", "Valor": correlacion.coeficiente_pearson},
            {"Indicador Clave (KPI)": "Diagnóstico de Correlación", "Valor": correlacion.interpretacion},
            {"Indicador Clave (KPI)": "Alertas de Riesgo Detectadas", "Valor": len(riesgo)},
        ])

        # Hoja 2: Rendimiento por Curso
        cursos_df = pd.DataFrame([c.model_dump() for c in cursos]) if cursos else pd.DataFrame(
            columns=["curso_id", "curso_nombre", "total_alumnos", "total_desaprobados", "tasa_reprobacion_pct", "promedio_curso"]
        )

        # Hoja 3: Alumnos en Riesgo (con Z-Score y Motivo)
        riesgo_df = pd.DataFrame([r.model_dump() for r in riesgo]) if riesgo else pd.DataFrame(
            columns=["estudiante_id", "nombre", "curso_nombre", "semestre", "asistencia", "nota_final", "z_score", "nivel_riesgo", "motivo"]
        )

        # Hoja 4: Ranking Ponderado y Percentiles
        ranking_df = pd.DataFrame([rk.model_dump() for rk in ranking]) if ranking else pd.DataFrame(
            columns=["puesto", "estudiante_id", "nombre", "carrera", "promedio_ponderado", "categoria_rendimiento"]
        )

        # Hoja 5: Base Consolidada
        base_df = self._df.sort_values(by="nota_final", ascending=False).copy() if not self._df.empty else pd.DataFrame()

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            resumen_df.to_excel(writer, sheet_name="Resumen_Ejecutivo", index=False)
            cursos_df.to_excel(writer, sheet_name="Rendimiento_Cursos", index=False)
            riesgo_df.to_excel(writer, sheet_name="Alumnos_en_Riesgo", index=False)
            ranking_df.to_excel(writer, sheet_name="Ranking_Estudiantes", index=False)

            if self._periodo == "Todos los Periodos" and not self._df.empty:
                evolucion = self.obtener_evolucion_semestral()
                if evolucion:
                    pd.DataFrame([e.model_dump() for e in evolucion]).to_excel(
                        writer, sheet_name="Evolucion_Semestral", index=False
                    )

            base_df.to_excel(writer, sheet_name="Base_Consolidada", index=False)

            for sheet_name in writer.sheets:
                worksheet = writer.sheets[sheet_name]
                for col in worksheet.columns:
                    max_len = max(len(str(cell.value or "")) for cell in col) + 4
                    worksheet.column_dimensions[col[0].column_letter].width = min(max_len, 45)

        output.seek(0)
        return output
    
    @property
    def is_empty(self) -> bool:
        return self._df.empty

    @property
    def periodo_activo(self) -> str:
        return self._periodo

    @property
    def dataframe(self) -> pd.DataFrame:
        """Retorna una copia inmutable del DataFrame para auditoría."""
        return self._df.copy()

    # -------------------------------------------------------------
    # 0. SEGMENTACIÓN TEMPORAL (Funciones Puras de Filtrado)
    # -------------------------------------------------------------
    def filtrar_por_semestre(self, semestre: Optional[str]) -> "AnalizadorAcademico":
        """
        Retorna una nueva instancia inmutable de AnalizadorAcademico
        filtrada para el ciclo académico seleccionado.
        """
        if not semestre or semestre.upper() in ["TODOS", "ALL", "TODOS LOS PERIODOS"]:
            return self

        if 'semestre' not in self._df.columns:
            return self

        sub_df = self._df[self._df['semestre'] == semestre].copy()
        return AnalizadorAcademico(sub_df, periodo=semestre)

    def obtener_semestres_disponibles(self) -> List[str]:
        """Retorna la lista ordenada de ciclos académicos registrados."""
        if self._df.empty or 'semestre' not in self._df.columns:
            return []
        semestres = sorted(list(self._df['semestre'].dropna().unique()))
        return semestres

    def obtener_evolucion_semestral(self) -> List[SemesterEvolutionItem]:
        """
        Calcula la evolución histórica de cohortes comparando métricas
        clave a lo largo de los semestres académicos registrados con Pandas.
        """
        if self._df.empty or 'semestre' not in self._df.columns:
            return []

        resultado: List[SemesterEvolutionItem] = []
        semestres = self.obtener_semestres_disponibles()

        for sem in semestres:
            df_sem = self._df[self._df['semestre'] == sem]
            total_est = int(df_sem['estudiante_id'].nunique())
            total_mat = len(df_sem)
            prom = float(np.round(np.mean(df_sem['nota_final']), 2))
            aprob = int(np.sum(df_sem['nota_final'] >= 10.5))
            tasa_aprob = float(np.round((aprob / total_mat) * 100, 2)) if total_mat > 0 else 0.0

            r = calculate_pearson_correlation(
                df_sem['porcentaje_asistencia'].to_numpy(),
                df_sem['nota_final'].to_numpy()
            )

            resultado.append(SemesterEvolutionItem(
                semestre=sem,
                total_estudiantes=total_est,
                total_matriculas=total_mat,
                promedio_general=prom,
                tasa_aprobacion=tasa_aprob,
                correlacion_asistencia_nota=r
            ))

        return resultado

    # -------------------------------------------------------------
    # 1. RESUMEN EJECUTIVO (KPIs)
    # -------------------------------------------------------------
    def generar_kpis(self) -> KPISummary:
        if self._df.empty:
            return KPISummary(
                total_estudiantes=0,
                total_cursos=0,
                promedio_general=0.0,
                tasa_aprobacion_global=0.0,
                correlacion_asistencia_nota=0.0,
                periodo_seleccionado=self._periodo
            )

        total_estudiantes = int(self._df['estudiante_id'].nunique())
        total_cursos = int(self._df['curso_id'].nunique())
        promedio_general = float(np.round(np.mean(self._df['nota_final']), 2))
        
        # Tasa de aprobación (nota >= 10.5)
        aprobados = np.sum(self._df['nota_final'] >= 10.5)
        tasa_aprobacion = float(np.round((aprobados / len(self._df)) * 100, 2))

        # Correlación global
        r = calculate_pearson_correlation(
            self._df['porcentaje_asistencia'].to_numpy(),
            self._df['nota_final'].to_numpy()
        )

        return KPISummary(
            total_estudiantes=total_estudiantes,
            total_cursos=total_cursos,
            promedio_general=promedio_general,
            tasa_aprobacion_global=tasa_aprobacion,
            correlacion_asistencia_nota=r,
            periodo_seleccionado=self._periodo
        )

    # -------------------------------------------------------------
    # 2. ANÁLISIS DE CORRELACIÓN ASISTENCIA VS NOTA (Gráfico Scatter)
    # -------------------------------------------------------------
    def analizar_correlacion_asistencia(self) -> CorrelacionResponse:
        if self._df.empty:
            return CorrelacionResponse(
                coeficiente_pearson=0.0,
                interpretacion="Sin datos para calcular",
                puntos=[],
                linea_tendencia={"slope": 0.0, "intercept": 0.0},
                periodo_seleccionado=self._periodo
            )

        asistencias = self._df['porcentaje_asistencia'].to_numpy()
        notas = self._df['nota_final'].to_numpy()

        r = calculate_pearson_correlation(asistencias, notas)
        regresion = calculate_linear_regression_line(asistencias, notas)

        # Interpretación semántica del coeficiente
        if r > 0.7:
            interpretacion = "Fuerte correlación positiva: mayor asistencia se traduce directamente en mejores notas."
        elif r > 0.4:
            interpretacion = "Correlación positiva moderada entre asistencia y rendimiento académico."
        elif r > 0:
            interpretacion = "Correlación débil: otros factores influyen más en la calificación final."
        else:
            interpretacion = "Sin correlación positiva evidente en este grupo de estudiantes."

        # Mapeo funcional para generar los puntos del Scatter Plot
        puntos: List[ScatterPoint] = list(map(
            lambda row: ScatterPoint(
                estudiante_id=str(row['estudiante_id']),
                estudiante_nombre=str(row.get('estudiante_nombre', row['estudiante_id'])),
                curso_nombre=str(row.get('curso_nombre', row['curso_id'])),
                semestre=str(row.get('semestre', self._periodo)),
                asistencia=float(row['porcentaje_asistencia']),
                nota_final=float(row['nota_final'])
            ),
            self._df.to_dict(orient='records')
        ))

        return CorrelacionResponse(
            coeficiente_pearson=r,
            interpretacion=interpretacion,
            puntos=puntos,
            linea_tendencia=regresion,
            periodo_seleccionado=self._periodo
        )

    # -------------------------------------------------------------
    # 3. TASA DE DESAPROBADOS POR CURSO (Gráficos de Barras)
    # -------------------------------------------------------------
    def obtener_desaprobados_por_curso(self) -> List[DesaprobadosPorCurso]:
        if self._df.empty:
            return []

        # Agrupación multidimensional con Pandas
        agrupado = self._df.groupby(['curso_id', 'curso_nombre']).agg(
            total_alumnos=('nota_final', 'count'),
            total_desaprobados=('nota_final', lambda s: int(np.sum(s < 10.5))),
            promedio_curso=('nota_final', lambda s: float(np.round(np.mean(s), 2)))
        ).reset_index()

        # Vectorización con NumPy para la tasa porcentual
        agrupado['tasa_reprobacion_pct'] = np.round(
            (agrupado['total_desaprobados'] / agrupado['total_alumnos']) * 100, 2
        )

        # Ordenar de mayor a menor reprobación (cuellos de botella primero)
        agrupado = agrupado.sort_values(by='tasa_reprobacion_pct', ascending=False)

        # Retornar DTOs mediante 'map'
        return list(map(
            lambda r: DesaprobadosPorCurso(
                curso_id=str(r['curso_id']),
                curso_nombre=str(r['curso_nombre']),
                total_alumnos=int(r['total_alumnos']),
                total_desaprobados=int(r['total_desaprobados']),
                tasa_reprobacion_pct=float(r['tasa_reprobacion_pct']),
                promedio_curso=float(r['promedio_curso'])
            ),
            agrupado.to_dict(orient='records')
        ))

    # -------------------------------------------------------------
    # 4. RANKING DE ESTUDIANTES (Cuadro de Honor y Percentiles)
    # -------------------------------------------------------------
    def generar_ranking(self) -> List[StudentRankingItem]:
        if self._df.empty:
            return []

        records = self._df.to_dict(orient='records')
        promedios = compute_weighted_student_averages(records)
        df_ranking = pd.DataFrame(promedios)

        if df_ranking.empty:
            return []

        # Ordenar por promedio ponderado descendente
        df_ranking = df_ranking.sort_values(by='promedio_ponderado', ascending=False).reset_index(drop=True)

        # Cálculo de percentiles acumulados con Pandas
        df_ranking['puesto'] = df_ranking.index + 1
        df_ranking['pct_rank'] = df_ranking['promedio_ponderado'].rank(pct=True)

        # Asignar categoría usando función pura funcional
        df_ranking['categoria_rendimiento'] = df_ranking['pct_rank'].apply(categorize_tier_by_percentile)

        return list(map(
            lambda r: StudentRankingItem(
                puesto=int(r['puesto']),
                estudiante_id=str(r['estudiante_id']),
                nombre=str(r['nombre']),
                carrera=str(r['carrera']),
                promedio_ponderado=float(r['promedio_ponderado']),
                categoria_rendimiento=str(r['categoria_rendimiento'])
            ),
            df_ranking.to_dict(orient='records')
        ))

    # -------------------------------------------------------------
    # 5. DETECCIÓN DE ALUMNOS EN RIESGO ACADÉMICO (Alerta Temprana)
    # -------------------------------------------------------------
    def detectar_estudiantes_en_riesgo(self) -> List[RiskStudentItem]:
        if self._df.empty:
            return []

        # Cálculo de Z-Score vectorizado con NumPy
        z_scores = calculate_z_score_vectorized(self._df['nota_final'].to_numpy())
        df_eval = self._df.assign(z_score=np.round(z_scores, 2))

        registros = df_eval.to_dict(orient='records')

        # Funcional: 'map' aplicando el clasificador de riesgo a cada registro
        evaluados: List[RiskStudentItem] = list(map(
            lambda r: self._construir_riesgo_item(r),
            registros
        ))

        # Funcional: 'filter' para extraer únicamente alumnos que están en riesgo
        en_riesgo = list(filter(lambda x: x.nivel_riesgo != "REGULAR", evaluados))

        # Ordenar primero los de ALTO RIESGO, luego menor nota
        return sorted(en_riesgo, key=lambda x: (0 if x.nivel_riesgo == "ALTO RIESGO" else 1, x.nota_final))

    @staticmethod
    def _construir_riesgo_item(r: Dict[str, Any]) -> RiskStudentItem:
        nivel, motivo = classify_risk(r['nota_final'], r['porcentaje_asistencia'])
        nombre_val = r.get('estudiante_nombre')
        curso_nombre_val = r.get('curso_nombre')

        return RiskStudentItem(
            estudiante_id=str(r['estudiante_id']),
            nombre=str(nombre_val if pd.notna(nombre_val) else r['estudiante_id']),
            curso_nombre=str(curso_nombre_val if pd.notna(curso_nombre_val) else r['curso_id']),
            semestre=str(r.get('semestre', 'N/A')),
            asistencia=float(r['porcentaje_asistencia']),
            nota_final=float(r['nota_final']),
            z_score=float(r['z_score']),
            nivel_riesgo=nivel,
            motivo=motivo
        )


def _pick_column(columns: List[str], candidates: List[str]) -> str | None:
    for c in candidates:
        if c in columns:
            return c
    return None


def clean_and_validate_csv(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Valida y limpia fila por fila un DataFrame cargado desde CSV.
    Retorna (DataFrame limpio, diccionario con reporte detallado de auditoría).
    """
    df = df.copy()
    df.columns = [str(col).strip().lower() for col in df.columns]
    cols = list(df.columns)

    col_codigo = _pick_column(cols, ["codigo_estudiante", "codigo", "id_estudiante", "alumno_id"])
    col_nombre = _pick_column(cols, ["nombre_estudiante", "nombre", "estudiante", "alumno"])
    col_curso = _pick_column(cols, ["codigo_curso", "curso", "nombre_curso", "asignatura"])
    col_nota = _pick_column(cols, ["nota_final", "nota", "promedio", "calificacion"])
    col_asist = _pick_column(cols, ["asistencia", "porcentaje_asistencia", "asistencia_pct"])

    valid_rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    seen_records = set()

    for idx, row in df.iterrows():
        csv_row_num = int(idx) + 2  # +1 por índice base 0, +1 por encabezado
        row_issues: List[str] = []

        # 1. Identificadores obligatorios
        codigo = str(row.get(col_codigo, "")).strip() if col_codigo else ""
        curso = str(row.get(col_curso, "")).strip() if col_curso else ""
        nombre = str(row.get(col_nombre, f"Estudiante {codigo}")).strip() if col_nombre else f"Estudiante {codigo}"

        if not codigo or codigo.lower() == "nan":
            row_issues.append("Código de estudiante vacío")
        if not curso or curso.lower() == "nan":
            row_issues.append("Curso vacío")

        # 2. Validación de Nota Final [0 - 20]
        raw_nota = row.get(col_nota, None) if col_nota else None
        nota_val = None
        try:
            nota_val = float(raw_nota)
            if pd.isna(nota_val) or not (0.0 <= nota_val <= 20.0):
                row_issues.append(f"Nota final {raw_nota} fuera de rango [0-20]")
        except (ValueError, TypeError):
            row_issues.append(f"Nota final '{raw_nota}' no numérica")

        # 3. Validación de Asistencia [0 - 100]
        raw_asist = row.get(col_asist, None) if col_asist else None
        asist_val = None
        try:
            asist_clean = str(raw_asist).replace("%", "").strip()
            asist_val = float(asist_clean)
            if pd.isna(asist_val) or not (0.0 <= asist_val <= 100.0):
                row_issues.append(f"Asistencia {raw_asist}% inválida")
        except (ValueError, TypeError):
            row_issues.append(f"Asistencia '{raw_asist}' no numérica")

        # 4. Detección de duplicados dentro del mismo CSV
        record_key = (codigo.upper(), curso.upper())
        if not row_issues and record_key in seen_records:
            row_issues.append(f"Registro duplicado ({codigo} - {curso})")

        if row_issues:
            errors.append({
                "row": csv_row_num,
                "reason": "; ".join(row_issues)
            })
        else:
            seen_records.add(record_key)
            valid_rows.append({
                "codigo_estudiante": codigo,
                "nombre_estudiante": nombre if nombre.lower() != "nan" else f"Estudiante {codigo}",
                "curso": curso,
                "nota_final": round(float(nota_val), 2),
                "asistencia": round(float(asist_val), 2),
            })

    clean_df = pd.DataFrame(valid_rows)
    processed_count = len(clean_df)
    discarded_count = len(errors)

    if discarded_count > 0:
        formatted_details = ", ".join(
            [f"Fila {err['row']} ({err['reason']})" for err in errors]
        )
        summary_message = (
            f"{processed_count} registros procesados con éxito. "
            f"{discarded_count} registros descartados: {formatted_details}."
        )
    else:
        summary_message = (
            f"{processed_count} registros procesados con éxito. "
            f"0 registros descartados (100% de integridad de datos)."
        )

    report = {
        "processed_count": processed_count,
        "discarded_count": discarded_count,
        "details": errors,
        "summary_message": summary_message,
    }
    return clean_df, report


def build_executive_excel(records_df: pd.DataFrame) -> io.BytesIO:
    """
    Construye un reporte ejecutivo multi-hoja en Excel (.xlsx) usando Pandas y OpenPyXL.
    """
    output = io.BytesIO()

    if records_df.empty:
        records_df = pd.DataFrame(
            columns=["codigo_estudiante", "nombre_estudiante", "curso", "nota_final", "asistencia"]
        )

    total_registros = len(records_df)
    promedio_general = round(float(records_df["nota_final"].mean()), 2) if total_registros else 0.0
    asistencia_prom = round(float(records_df["asistencia"].mean()), 2) if total_registros else 0.0
    aprobados = int((records_df["nota_final"] >= 11.5).sum()) if total_registros else 0
    tasa_aprobacion = round((aprobados / total_registros) * 100, 2) if total_registros else 0.0

    en_riesgo_df = records_df[
        (records_df["nota_final"] < 11.5) | (records_df["asistencia"] < 70.0)
    ].copy()

    # Hoja 1: KPIs Ejecutivos
    resumen_df = pd.DataFrame([
        {"Indicador Clave (KPI)": "Total de Registros Evaluados", "Valor": total_registros},
        {"Indicador Clave (KPI)": "Promedio General de Notas", "Valor": promedio_general},
        {"Indicador Clave (KPI)": "Asistencia Promedio (%)", "Valor": f"{asistencia_prom}%"},
        {"Indicador Clave (KPI)": "Tasa de Aprobación (%)", "Valor": f"{tasa_aprobacion}%"},
        {"Indicador Clave (KPI)": "Estudiantes en Riesgo Académico", "Valor": len(en_riesgo_df)},
    ])

    # Hoja 2: Rendimiento por Curso
    if not records_df.empty and "curso" in records_df.columns:
        cursos_df = (
            records_df.groupby("curso", as_index=False)
            .agg(
                Matriculados=("nota_final", "count"),
                Promedio_Nota=("nota_final", lambda s: round(float(s.mean()), 2)),
                Nota_Maxima=("nota_final", "max"),
                Nota_Minima=("nota_final", "min"),
                Asistencia_Promedio=("asistencia", lambda s: round(float(s.mean()), 2)),
                Desaprobados=("nota_final", lambda s: int((s < 11.5).sum())),
            )
            .sort_values(by="Promedio_Nota", ascending=True)
        )
    else:
        cursos_df = pd.DataFrame(
            columns=["curso", "Matriculados", "Promedio_Nota", "Nota_Maxima", "Nota_Minima", "Asistencia_Promedio", "Desaprobados"]
        )

    # Hoja 3: Alumnos en Riesgo
    if not en_riesgo_df.empty:
        en_riesgo_df = en_riesgo_df.sort_values(by=["nota_final", "asistencia"], ascending=True)

    # Hoja 4: Ranking y Base Consolidada
    ranking_df = records_df.sort_values(by="nota_final", ascending=False).copy()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        resumen_df.to_excel(writer, sheet_name="Resumen_Ejecutivo", index=False)
        cursos_df.to_excel(writer, sheet_name="Rendimiento_Cursos", index=False)
        en_riesgo_df.to_excel(writer, sheet_name="Alumnos_en_Riesgo", index=False)
        ranking_df.to_excel(writer, sheet_name="Base_Consolidada", index=False)

        for sheet_name in writer.sheets:
            worksheet = writer.sheets[sheet_name]
            for col in worksheet.columns:
                max_len = max(len(str(cell.value or "")) for cell in col) + 4
                worksheet.column_dimensions[col[0].column_letter].width = min(max_len, 45)

    output.seek(0)
    return output
