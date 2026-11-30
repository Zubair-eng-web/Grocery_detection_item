import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import app.models  # noqa: F401  (register tables)
from app.api import (analytics, assistant, barcode, dashboard, detection, expiry, freshness, inventory, notifications, nutrition,
                     prices, products, recipes, shopping, system, waste)
from app.core.config import settings
from app.database.seed import seed_if_empty
from app.database.session import Base, SessionLocal, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("freshscan")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        seed_if_empty(db)
    log.info("FreshScan AI backend ready")
    yield


app = FastAPI(title="FreshScan AI API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["*"])


@app.middleware("http")
async def security_headers_and_timing(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    log.info("%s %s -> %s (%.0f ms)", request.method, request.url.path, response.status_code,
             (time.perf_counter() - start) * 1000)
    return response


@app.exception_handler(Exception)
async def unhandled(_request: Request, exc: Exception):
    log.exception("Unhandled error: %s", exc)
    return JSONResponse({"detail": "Internal server error"}, status_code=500)


for r in (system.router, dashboard.router, inventory.router, products.router, notifications.router,
          detection.router, shopping.router, expiry.router, freshness.router, barcode.router, waste.router, prices.router, nutrition.router, recipes.router, assistant.router, analytics.router):
    app.include_router(r)

from app.api.data_tools import router as data_tools_router  # noqa: E402

app.include_router(data_tools_router)

from app.api.ocr_expiry import router as ocr_router  # noqa: E402

app.include_router(ocr_router)
