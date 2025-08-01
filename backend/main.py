import json
import sys
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from psycopg2 import pool
import uvicorn

# Import the routers
from api.departments import router as department_router # ADD THIS LINE
from api.video import router as video_router
from api.auth import router as auth_router 
from api.cameras import router as camera_router
from api.super_admin import router as super_admin_router
from api.admin import router as admin_router
from api.employee import router as employee_router

from core.tracker import FaceTrackingSystem
from dependencies import app_state

# Create the FastAPI app instance
app = FastAPI(
    title="Face Recognition API", 
    version="1.5.0",
    description="API for face recognition, attendance, and video streaming with role-based access control and tracker management."
)

# Set up CORS (Cross-Origin Resource Sharing) middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    """
    This function runs once when the FastAPI application starts.
    It loads the config and initializes the FaceTrackingSystem.
    The system does NOT start tracking automatically anymore.
    """
    print("--- Server is starting up ---")
    try:
        print("Loading API configuration from config.json...")
        with open("config.json", "r") as f:
            config = json.load(f)

        api_config = config.get("api", {})
        db_config = config.get("database", {})

        if not api_config:
            raise ValueError("API configuration not found in config.json")
        if not db_config:
            raise ValueError("Database configuration not found in config.json")

        print("Initializing Database Connection Pool...")
        # Using a thread-safe pool as FastAPI runs sync routes in a thread pool,
        # and the tracker is heavily multi-threaded.
        db_pool = pool.ThreadedConnectionPool(
            minconn=2, maxconn=20, **db_config
        )
        app_state["db_pool"] = db_pool
        print("Database Connection Pool initialized.")

        print("Initializing Face Tracking System...")
        tracker = FaceTrackingSystem(api_config=api_config)
        
        app_state["tracker"] = tracker
        
        # REMOVED: The tracker is no longer started automatically.
        # It must be started via the /superadmin/tracker/start endpoint.
        print("--- Startup complete. Server is ready. ---")
        print("[INFO] Face Tracking Service is initialized but NOT running. Start it via the API.")

    except FileNotFoundError:
        print("FATAL ERROR: config.json not found. The server cannot start.")
        sys.exit(1)
    except Exception as e:
        if "db_pool" in app_state and app_state["db_pool"]:
            print("Closing database pool due to startup error...")
            app_state["db_pool"].closeall()
        print(f"FATAL ERROR during startup: {e}")
        sys.exit(1)


@app.on_event("shutdown")
async def shutdown_event():
    """
    This function runs once when the FastAPI application shuts down.
    It gracefully stops the FaceTrackingSystem.
    """
    print("--- Server is shutting down ---")
    if "tracker" in app_state:
        app_state["tracker"].shutdown()
    if "db_pool" in app_state:
        print("Closing database connection pool...")
        app_state["db_pool"].closeall()
        print("Database connection pool closed.")
    print("--- Shutdown complete ---")

# Include all the application routers
app.include_router(auth_router)
app.include_router(camera_router)
app.include_router(video_router)
app.include_router(super_admin_router)
app.include_router(admin_router)
app.include_router(department_router)
app.include_router(employee_router)


@app.get("/", tags=["Root"])
async def read_root():
    """A simple root endpoint to confirm the server is running."""
    return {"message": "Welcome to the Face Recognition API. Please login at /auth/token."}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
