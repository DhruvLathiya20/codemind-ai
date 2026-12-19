# FastAPI creates our backend web server and handles HTTP requests
from fastapi import FastAPI
# CORSMiddleware allows our React frontend (port 5173) to talk to this backend (port 8000)
from fastapi.middleware.cors import CORSMiddleware

# Import all API endpoints defined in app/api/routes.py
from app.api.routes import router

# Create the main FastAPI application object
app = FastAPI(
    # Name shown in the Swagger docs page (/docs)
    title="CodeMind AI",
    # Short description shown in Swagger docs
    description="Local-first AI GitHub Repository Assistant",
    # Current API version
    version="0.1.0",
)

# Register CORS rules so the browser does not block frontend -> backend requests
app.add_middleware(
    CORSMiddleware,
    # Only allow requests from our local Vite React dev server
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    # Allow cookies/credentials if needed
    allow_credentials=True,
    # Allow all HTTP methods (GET, POST, DELETE, etc.)
    allow_methods=["*"],
    # Allow all HTTP request headers (like Content-Type: application/json)
    allow_headers=["*"],
)

# Attach all /api/... routes from routes.py to the main FastAPI app
app.include_router(router)
