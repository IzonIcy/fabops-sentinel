"""
FabOps Sentinel - Backend Server

yo this is like the main file that starts everythin up fr fr
it creates the fastapi app and hooks up all the routes n stuff

to run: uvicorn main:app --reload
or like: python -m uvicorn main:app --reload (idk either works lol)
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from auth import BearerTokenMiddleware, get_api_token
from database.db import init_db
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from rate_limit import PaidEndpointRateLimitMiddleware
from routers import frames, jobs, machines, reports, seed, sessions

print("FabOps Sentinel booting up...")


@asynccontextmanager
async def lifespan(application: FastAPI):
    """runs once when the server starts, sets up the database tables n stuff"""
    init_db()
    print("=== FabOps Sentinel is running! (no cap) ===")
    print("API docs at http://localhost:8000/docs")
    yield
    # cleanup goes here if needed (but like, do we even need it? lmao)


# create the app!
app = FastAPI(
    title="FabOps Sentinel",
    description="AI that watches your 3d printer, laser cutter, and cnc",
    version="0.1.0",
    lifespan=lifespan,
)

# The dashboard polls /api/jobs and /api/reports every 5 seconds and those
# payloads grow with every completed job. Gzip cuts a 200-job poll cycle
# from ~265 KB to ~5 KB. Added first so it sits inside the BaseHTTPMiddleware
# layers and sees the raw route response, which keeps minimum_size honest.
app.add_middleware(GZipMiddleware, minimum_size=500)

# Bearer-token auth on every /api route. With FABOPS_API_TOKEN set, all
# non-public routes require the token; without it, only loopback clients
# are served so an accidentally exposed port isn't an open API.
app.add_middleware(BearerTokenMiddleware)

# Frame analysis forwards images to a paid vision API on every call. Cap it
# per client (default 10/min, ANALYZE_RATE_LIMIT_PER_MINUTE to change or 0
# to disable) so a runaway frontend loop doesn't become an API bill.
app.add_middleware(PaidEndpointRateLimitMiddleware)

if get_api_token():
    print("[config] FABOPS_API_TOKEN set — bearer auth enforced on /api routes")
else:
    print("[config] ⚠️  FABOPS_API_TOKEN NOT set — API is open to local clients only.")
    print("[config]    Non-local clients will be rejected until you set a token.")

# this took me forever to figure out omg
# lets the dashboard (localhost:3000) talk to the backend
# without getting CORS errors (that was so annoying to figure out fr fr)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# connect all the route files (lowkey there's alot of them)
app.include_router(machines.router)
app.include_router(jobs.router)
app.include_router(frames.router)
app.include_router(reports.router)
app.include_router(sessions.router)
app.include_router(seed.router)


@app.get("/api/health")
def health_check():
    """just checks the server is alive (hopefully lol)"""
    return {"status": "ok", "service": "FabOps Sentinel"}


@app.get("/api/debug/env")
def debug_env():
    """check environment config without exposing secrets (for debugging)"""
    # Debug endpoints leak config metadata (base URL, model, filesystem
    # paths). Disabled unless FABOPS_DEBUG=1 so it can't ship accidentally.
    if os.getenv("FABOPS_DEBUG", "").strip().lower() not in {"1", "true", "yes"}:
        return {"error": "debug endpoint disabled; set FABOPS_DEBUG=1 to enable"}

    from services import vision

    key_status = "set" if vision.API_KEY else "not set"
    env_key_status = "set" if os.environ.get("OPENAI_API_KEY") else "not set"
    return {
        "vision_module_api_key": key_status,
        "os_environ_api_key": env_key_status,
        "env_file_exists": Path(__file__).parent.joinpath(".env").exists(),
        "env_file_path": str(Path(__file__).parent / ".env"),
        "base_url": vision.CONFIG.base_url,
        "model": vision.CONFIG.model,
        "local_endpoint": vision.CONFIG.is_local,
        "reference_images": {
            machine_type: {
                "good": len(refs.good),
                "defect": len(refs.defect),
                "missing": len(refs.missing),
            }
            for machine_type, refs in vision.REFERENCE_SETS.items()
        },
        "note": "Go to http://localhost:8000/api/debug/env in your browser to check",
    }


@app.get("/")
def root():
    """home page idk why anyone would go here but whatev"""
    return {"message": "FabOps Sentinel API is running! 🎉"}


def main():
    """start the API server when running this file directly"""
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=False)


if __name__ == "__main__":
    main()
