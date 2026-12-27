from fastapi import APIRouter, Depends

from app.api.routes import (
    appointments,
    auth,
    expense_references,
    financial,
    health,
    pet_references,
    pets,
    product_references,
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
api_router.include_router(pet_references.router)
api_router.include_router(pets.router)
api_router.include_router(services.router)
api_router.include_router(appointments.router)
api_router.include_router(product_references.router)
api_router.include_router(products.router)
api_router.include_router(sales.router)
api_router.include_router(financial.router)
api_router.include_router(expense_references.router)
