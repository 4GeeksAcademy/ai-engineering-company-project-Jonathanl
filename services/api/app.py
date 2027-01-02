"""Local Nexova API and backoffice entry point."""

import csv
import io
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from time import perf_counter

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from services.api.database import CompanyDatabase, initialize_sqlmodel_engine
from services.api.auth import router as auth_router
from services.api.incidents import CATEGORIES, STATUSES, analyze_stream, render_csv
from services.api.incident_store import IncidentStore
from services.api.incident_routes import router as incident_router
from services.api.incident_models import IncidentCategory, IncidentStatus
from services.api.profiles import router as profiles_router
from services.api.routers.telemetry import router as telemetry_router
from services.api.routers.inventory import router as inventory_router
from services.api.security import get_current_user
from scripts.seed_incidents import seed_incidents as seed_historical_incidents
from services.api.settings import load_settings
from services.api.supplier_seed import SUPPLIERS_SEED
from services.api.supplier_store import SupplierStore
from services.api.suppliers import router as suppliers_router
from services.api.user_service import UserService
from services.api.users import router as users_router


ROOT = Path(__file__).resolve().parents[2]
MAX_REQUEST_SIZE = 5 * 1024 * 1024
logger = logging.getLogger(__name__)


class IncidentSatisfactionResponse(BaseModel):
    closed: int = Field(ge=0)
    scored: int = Field(ge=0)
    average: float | None
    distribution: dict[str, int]


class IncidentAnalysisResponse(BaseModel):
    total: int = Field(ge=0)
    valid: int = Field(ge=0)
    invalid: int = Field(ge=0)
    invalid_reasons: dict[str, int]
    categories: dict[str, int]
    statuses: dict[str, int]
    satisfaction: IncidentSatisfactionResponse


def create_app(
    supplier_db_path: Path | None = None,
    *,
    seed_incidents_on_startup: bool | None = None,
):
    db_path = supplier_db_path or ROOT / "data" / "runtime" / "suppliers.json"
    should_seed_incidents = supplier_db_path is None if seed_incidents_on_startup is None else seed_incidents_on_startup

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        settings = load_settings()
        
        # Inicializar SQLModel engine para Supabase
        try:
            initialize_sqlmodel_engine()
            logger.info("✅ SQLModel engine initialized successfully - Connected to Supabase")
        except Exception as e:
            logger.error("❌ Failed to initialize SQLModel engine: %s", str(e))
            raise
        
        if should_seed_incidents:
            inserted, valid, invalid = seed_historical_incidents(db_path=db_path)
            logger.info(
                "Historical incidents seed: %s valid, %s inserted, %s invalid.",
                valid,
                inserted,
                len(invalid),
            )
            for row_number, reasons in invalid:
                logger.warning("Historical incidents CSV row %s discarded: %s", row_number, ", ".join(reasons))

        database = CompanyDatabase(db_path)
        try:
            supplier_store = SupplierStore(database)
            supplier_store.seed_if_empty(SUPPLIERS_SEED)
            app.state.settings = settings
            app.state.database = database
            app.state.supplier_store = supplier_store
            app.state.incident_store = IncidentStore(database)
            app.state.user_service = UserService(database)
            yield
        finally:
            database.close()

    app = FastAPI(lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3001"],
        allow_origin_regex=r"https://[a-z0-9-]+-3001\.app\.github\.dev",
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )
    latest = None
    lock = Lock()

    @app.middleware("http")
    async def log_http_timing(request: Request, call_next):
        started_at = perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        finally:
            duration_ms = (perf_counter() - started_at) * 1000
            logger.info(
                "HTTP method=%s path=%s status=%d duration_ms=%.2f",
                request.method,
                request.url.path,
                status_code,
                duration_ms,
            )

    @app.middleware("http")
    async def apply_response_headers(request: Request, call_next):
        if request.headers.get("content-length", "").isdigit() and int(request.headers["content-length"]) > MAX_REQUEST_SIZE:
            response = JSONResponse({"error": "El archivo supera el limite de 5 MB."}, status_code=413)
        else:
            response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, error: StarletteHTTPException):
        if error.status_code == 400 and request.url.path == "/api/incidents/analyze":
            message = "Solicitud multipart incorrecta."
        else:
            # Only expose details from errors explicitly raised by our API.
            # Framework/dependency errors may contain implementation details.
            message = (
                error.detail
                if isinstance(error.detail, str) and request.url.path.startswith("/api/")
                else "No se pudo completar la solicitud."
            )
        return JSONResponse({"error": message}, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(request: Request, error: RequestValidationError):
        return JSONResponse(
            {"error": {"field": "request", "message": "La solicitud contiene datos no válidos."}},
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, error: Exception):
        logger.error(
            "Unhandled API error for %s %s (%s)",
            request.method,
            request.url.path,
            type(error).__name__,
        )
        return JSONResponse(
            {"error": "Ha ocurrido un error interno. Inténtalo de nuevo más tarde."},
            status_code=500,
        )

    @app.post(
        "/api/incidents/analyze",
        response_model=IncidentAnalysisResponse,
        dependencies=[Depends(get_current_user)],
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "multipart/form-data": {
                        "schema": {
                            "type": "object",
                            "required": ["file"],
                            "properties": {
                                "file": {"type": "string", "format": "binary"}
                            },
                        }
                    }
                },
            }
        },
        responses={
            400: {"description": "Solicitud multipart o archivo vacío/incompleto."},
            413: {"description": "El archivo supera 5 MB."},
            415: {"description": "Tipo de solicitud o extensión no admitidos."},
            422: {"description": "CSV no válido o no codificado en UTF-8."},
        },
    )
    async def analyze(request: Request):
        nonlocal latest
        if request.headers.get("content-type", "").split(";", 1)[0].strip() != "multipart/form-data":
            return JSONResponse({"error": "Envia el CSV como multipart/form-data en el campo file."}, status_code=415)
        try:
            form = await request.form()
        except (ValueError, OSError):
            return JSONResponse({"error": "No se pudo leer el formulario. Vuelve a intentarlo."}, status_code=400)
        upload = form.get("file")
        if upload is None or not getattr(upload, "filename", None):
            return JSONResponse({"error": "Falta el archivo CSV en el campo file."}, status_code=400)
        if not upload.filename.lower().endswith(".csv"):
            return JSONResponse({"error": "El archivo debe tener extension .csv."}, status_code=415)
        try:
            content = await upload.read(MAX_REQUEST_SIZE + 1)
        except OSError:
            return JSONResponse({"error": "No se pudo leer el archivo. Vuelve a intentarlo."}, status_code=400)
        if len(content) > MAX_REQUEST_SIZE:
            return JSONResponse({"error": "El archivo supera el limite de 5 MB."}, status_code=413)
        if not content.strip():
            return JSONResponse({"error": "El archivo CSV esta vacio."}, status_code=400)
        try:
            results = analyze_stream(io.StringIO(content.decode("utf-8-sig"), newline=""))
        except UnicodeError:
            return JSONResponse({"error": "El CSV debe estar codificado en UTF-8."}, status_code=422)
        except csv.Error:
            return JSONResponse({"error": "Formato CSV incorrecto: revisa comas y comillas."}, status_code=422)
        except ValueError:
            return JSONResponse({"error": "El CSV no tiene el formato o los datos requeridos."}, status_code=422)

        scores = results["scores"]
        summary = {
            "total": results["total"],
            "valid": results["valid"],
            "invalid": results["invalid"],
            "invalid_reasons": dict(results["invalid_reasons"]),
            "categories": {key: results["categories"][key] for key in CATEGORIES},
            "statuses": {key: results["statuses"][key] for key in STATUSES},
            "satisfaction": {
                "closed": results["closed"],
                "scored": len(scores),
                "average": round(sum(scores) / len(scores), 2) if scores else None,
                "distribution": {str(score): results["score_counts"][score] for score in range(1, 6)},
            },
        }
        with lock:
            latest = render_csv(results)
        return summary

    @app.get(
        "/api/incidents/results/export",
        response_model=None,
        dependencies=[Depends(get_current_user)],
        responses={
            200: {"description": "Archivo CSV agregado.", "content": {"text/csv": {}}},
            404: {"description": "No hay un análisis disponible; error JSON."},
        },
    )
    async def export():
        with lock:
            content = latest
        if content is None:
            return JSONResponse({"error": "Todavia no hay un analisis disponible para descargar."}, status_code=404)
        return Response(
            content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="results.csv"'},
        )

    @app.get(
        "/",
        response_model=None,
        responses={302: {"description": "Redirección a /uis/backoffice/.", "headers": {"Location": {"schema": {"type": "string"}}}}},
    )
    async def home():
        return RedirectResponse("/uis/backoffice/incidents.html", status_code=302)

    app.include_router(suppliers_router)
    app.include_router(incident_router)
    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(profiles_router)
    app.include_router(inventory_router)
    app.include_router(telemetry_router)
    backoffice_dir = ROOT / "uis" / "backoffice"
    uis_dir = ROOT / "uis"
    if backoffice_dir.is_dir():
        app.mount("/uis/backoffice", StaticFiles(directory=backoffice_dir, html=True), name="backoffice")
    if uis_dir.is_dir():
        app.mount("/uis", StaticFiles(directory=uis_dir, html=True), name="uis")

    return app


app = create_app()