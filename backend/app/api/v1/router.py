from fastapi import APIRouter

from app.api.v1.endpoints import analytics, auth, ftw, masters, rbac

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Auth"])
api_router.include_router(rbac.router, tags=["Users & Dynamic RBAC"])
api_router.include_router(masters.router, prefix="/masters", tags=["Master Data"])
api_router.include_router(ftw.router, prefix="/ftw", tags=["Fit-To-Work & Master Questions"])
api_router.include_router(analytics.router, tags=["Analytics & Search"])
