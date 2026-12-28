import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import auth, candidates, credits, jobs
from app.config import get_settings
from app.errors import DomainError
from app.features import import_feature_modules
from app.registry import load_features

load_features()

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="miniHRM API", version="0.1.0")

_UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def csrf_guard(request: Request, call_next):  # type: ignore[no-untyped-def]
    """Block cross-site state changes.

    Unsafe methods need a known Origin (if sent) and a custom header.

    Browsers cannot add the custom header cross-site without a CORS preflight, which we never allow.
    """
    if request.method in _UNSAFE and request.url.path.startswith("/api/"):
        origin = request.headers.get("origin")
        allowed = get_settings().allowed_origins
        same_origin = (
            origin is not None and origin == f"{request.url.scheme}://{request.url.netloc}"
        )
        if origin and origin not in allowed and not same_origin:
            return _error(403, "bad_origin", "Yêu cầu không hợp lệ.")
        if request.headers.get("x-requested-with") != "minihrm":
            return _error(403, "csrf", "Yêu cầu không hợp lệ.")
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


def _error(status: int, code: str, message: str, details: object = None) -> JSONResponse:
    body: dict[str, object] = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return JSONResponse(status_code=status, content={"error": body})


@app.exception_handler(DomainError)
async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
    return _error(exc.status_code, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = [{"loc": list(e.get("loc", [])), "msg": e.get("msg", "")} for e in exc.errors()]
    return _error(422, "validation_error", "Dữ liệu nhập chưa đúng.", details)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(candidates.router)
app.include_router(credits.router)

for _mod in import_feature_modules("api"):
    app.include_router(_mod.router)
