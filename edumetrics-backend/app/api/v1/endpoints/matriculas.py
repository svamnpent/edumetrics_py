from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models.matricula import Matricula
from app.schemas.matricula import MatriculaCreate, MatriculaResponse
from app.schemas.analytics import CsvUploadFeedback
from app.services.academic_service import AcademicService
from app.services.seeder import seed_database

router = APIRouter()


@router.get("/", response_model=List[MatriculaResponse], summary="Listar Matrículas y Calificaciones")
def list_matriculas(db: Session = Depends(get_db)):
    return db.query(Matricula).all()


@router.post("/", response_model=MatriculaResponse, status_code=status.HTTP_201_CREATED, summary="Registrar Matrícula/Nota")
def create_matricula(matricula: MatriculaCreate, db: Session = Depends(get_db)):
    nueva = Matricula(**matricula.model_dump())
    db.add(nueva)
    db.commit()
    db.refresh(nueva)
    return nueva


@router.post("/upload-csv", response_model=CsvUploadFeedback, summary="Carga Masiva de Actas vía CSV")
async def upload_csv_actas(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Recibe un archivo CSV subido desde Angular,
    lo audita y limpia fila por fila con Pandas,
    persiste los registros válidos en SQLite y retorna feedback detallado.
    """
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo debe tener formato .csv"
        )

    content = await file.read()
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        decoded = content.decode("latin-1")

    service = AcademicService(db)
    try:
        resultado = service.import_csv_data(decoded)
        return resultado
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Error al procesar CSV: {str(e)}")


@router.post("/seed", summary="Poblar Base de Datos con Datos de Prueba Multi-Semestre")
def trigger_seed(
    force_reset: bool = False,
    db: Session = Depends(get_db)
):
    """Genera datos sintéticos iniciales para pruebas y sustentación (con semestres 2024-2, 2025-1, 2025-2)."""
    return seed_database(db, total_estudiantes=50, force_reset=force_reset)