"""Central API router aggregating all feature modules."""

from fastapi import APIRouter

from app.api.appointments import router as appointments_router
from app.api.auth import router as auth_router
from app.api.billing import invoices_router, payments_router
from app.api.chat import router as chat_router
from app.api.dashboard import router as dashboard_router
from app.api.doctors import router as doctors_router
from app.api.ml import router as ml_router
from app.api.patients import router as patients_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(patients_router)
api_router.include_router(doctors_router)
api_router.include_router(appointments_router)
api_router.include_router(invoices_router)
api_router.include_router(payments_router)
api_router.include_router(dashboard_router)
api_router.include_router(ml_router)
api_router.include_router(chat_router)
