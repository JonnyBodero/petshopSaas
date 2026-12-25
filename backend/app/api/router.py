from fastapi import APIRouter, Depends

from app.api.routes import (
    appointments,
    auth,
    financial,
    health,
    pets,
    products,
    sales,
    services,
    tenants,
    tutors,
    users,
)
from app.core.dependencies import reject_client_tenant_id

api_router = APIRouter(dependencies=[Depends(reject_client_tenant_id)])
api_router.include_router(health.router)
api_router.include_router(tenants.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(tutors.router)
api_router.include_router(pets.router)
api_router.include_router(services.router)
api_router.include_router(appointments.router)
api_router.include_router(products.router)
api_router.include_router(sales.router)
api_router.include_router(financial.router)
