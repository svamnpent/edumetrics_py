from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.services.academic_service import AcademicService
from app.schemas.analytics import (
    KPISummary,
    CorrelacionResponse,
    DesaprobadosPorCurso,
    StudentRankingItem,
    RiskStudentItem,
    SemesterEvolutionItem
)

router = APIRouter()


@router.get("/semestres", response_model=List[str], summary="Listar Periodos Académicos Disponibles")
def get_semestres_disponibles(db: Session = Depends(get_db)):
    """
    Retorna la lista de ciclos o periodos académicos registrados en la base de datos
    (ej: ['2024-2', '2025-1', '2025-2']) para poblar el selector global en Angular.
    """
    service = AcademicService(db)
    analizador = service.get_analizador()
    return analizador.obtener_semestres_disponibles()


@router.get("/evolucion-semestral", response_model=List[SemesterEvolutionItem], summary="Comparación Histórica de Cohortes")
def get_evolucion_semestral(db: Session = Depends(get_db)):
    """
    Compara métricas globales (promedio, tasa de aprobación, matrículas) a lo largo
    de los diferentes periodos académicos para análisis de evolución histórica.
    """
    service = AcademicService(db)
    analizador = service.get_analizador()
    return analizador.obtener_evolucion_semestral()


@router.get("/kpis", response_model=KPISummary, summary="Obtener KPIs Ejecutivos")
def get_kpis(
    semestre: Optional[str] = Query(None, description="Periodo académico (ej: '2025-1') o vacío para consolidado"),
    db: Session = Depends(get_db)
):
    """
    Retorna métricas globales calculadas con Pandas y NumPy para el periodo especificado:
    total alumnos, cursos, promedio general, tasa de aprobación y correlación global.
    """
    service = AcademicService(db)
    analizador = service.get_analizador(semestre=semestre)
    return analizador.generar_kpis()


@router.get("/correlacion", response_model=CorrelacionResponse, summary="Datos de Correlación Asistencia vs Nota")
def get_correlacion(
    semestre: Optional[str] = Query(None, description="Periodo académico (ej: '2025-1')"),
    db: Session = Depends(get_db)
):
    """
    Retorna coeficiente de Pearson, línea de regresión y puntos individuales
    para graficar el Scatter Plot en Angular filtrado por periodo.
    """
    service = AcademicService(db)
    analizador = service.get_analizador(semestre=semestre)
    return analizador.analizar_correlacion_asistencia()


@router.get("/desaprobados-por-curso", response_model=List[DesaprobadosPorCurso], summary="Desaprobados por Asignatura")
def get_desaprobados_por_curso(
    semestre: Optional[str] = Query(None, description="Periodo académico (ej: '2025-1')"),
    db: Session = Depends(get_db)
):
    """
    Retorna el porcentaje y total de alumnos desaprobados por cada curso
    en el periodo especificado para alimentar gráficos de barras en el frontend.
    """
    service = AcademicService(db)
    analizador = service.get_analizador(semestre=semestre)
    return analizador.obtener_desaprobados_por_curso()


@router.get("/ranking", response_model=List[StudentRankingItem], summary="Cuadro de Honor y Ranking Estudiantil")
def get_ranking(
    semestre: Optional[str] = Query(None, description="Periodo académico (ej: '2025-1')"),
    db: Session = Depends(get_db)
):
    """
    Retorna ranking ordenado por promedio ponderado de créditos en el periodo,
    calculando décimo, quinto y tercio superior mediante percentiles con Pandas.
    """
    service = AcademicService(db)
    analizador = service.get_analizador(semestre=semestre)
    return analizador.generar_ranking()


@router.get("/estudiantes-riesgo", response_model=List[RiskStudentItem], summary="Alerta Temprana de Alumnos en Riesgo")
def get_estudiantes_en_riesgo(
    semestre: Optional[str] = Query(None, description="Periodo académico (ej: '2025-1')"),
    db: Session = Depends(get_db)
):
    """
    Detecta estudiantes con riesgo de desaprobación o inhabilitación por inasistencias
    en el periodo académico evaluado.
    """
    service = AcademicService(db)
    analizador = service.get_analizador(semestre=semestre)
    return analizador.detectar_estudiantes_en_riesgo()


@router.get("/export/excel", summary="Exportar Reporte Ejecutivo en Excel (.xlsx)")
def export_reporte_ejecutivo_excel(
    semestre: Optional[str] = Query(None, description="Periodo académico (ej: '2025-1') o vacío para consolidado"),
    db: Session = Depends(get_db)
):
    """
    Genera y descarga un libro Excel (.xlsx) multi-hoja con KPIs, rendimiento por curso,
    alumnos en riesgo, ranking ponderado y base consolidada usando Pandas y OpenPyXL.
    """
    service = AcademicService(db)
    excel_stream = service.exportar_excel_ejecutivo(semestre=semestre)
    sufijo = f"_{semestre}" if semestre else "_Consolidado"
    filename = f"Reporte_Ejecutivo_EduMetrics{sufijo}.xlsx"

    return StreamingResponse(
        excel_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )
