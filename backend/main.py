from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings
from database import engine, Base
from routes import auth_routes, claims_routes, dashboard_routes

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI Insurance Claims Assistant API")

# Configure CORS using explicit origins from settings (no wildcard + credentials).
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)

# Include Routers
app.include_router(auth_routes.router)
app.include_router(claims_routes.router)
app.include_router(dashboard_routes.router)

@app.get("/")
def read_root():
    return {"message": "Welcome to AI Insurance Claims Assistant API"}
