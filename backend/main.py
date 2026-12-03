"""
FabOps Sentinel - Backend Server

yo this is like the main file that starts everythin up fr fr
it creates the fastapi app and hooks up all the routes n stuff

to run: uvicorn main:app --reload
or like: python -m uvicorn main:app --reload (idk either works lol)
"""

from contextlib import asynccontextmanager
from dotenv import load_dotenv
from pathlib import Path
import os
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from auth import BearerTokenMiddleware, get_api_token
from database.db import init_db
from rate_limit import PaidEndpointRateLimitMiddleware
from routers import machines, jobs, frames, reports, sessions, seed
from services.vision import CONFIG as VISION_CONFIG

print("FabOps Sentinel booting up...")

# load .env — using Path resolution so it works no matter where you run from
_env_file = Path(__file__).parent / ".env"
if _env_file.exists():
    load_dotenv(_env_file)
    print(f"[config] loaded .env from {_env_file}")
else:
    print(f"[config] ⚠️  .env file NOT FOUND at {_env_file}")
    print("[config]    Copy .env.example to .env and add your keys:")
    print(f"[config]    On Mac/Linux:  cp {_env_file}.example {_env_file}")
    print(f"[config]    On Windows:    copy {_env_file}.example {_env_file}")
    print(f"[config]    cwd={Path.cwd()}, __file__={__file__}")

# check if the API key was loaded (saves us from debugging later lol)
# NOTE: never print key material here — boot logs get pasted into bug reports
_api_key = VISION_CONFIG.api_key
if _api_key:
    print("[config] OPENAI_API_KEY loaded ✓")
elif VISION_CONFIG.is_local:
    print("[config] no OPENAI_API_KEY set, local vision endpoint needs none")
else:
    print("[config] ⚠️  WARNING: OPENAI_API_KEY not found in .env!")
print(
    f"[config] vision endpoint = {VISION_CONFIG.chat_completions_url} "
    f"(local={VISION_CONFIG.is_local})"
)
print(f"[config] vision model = {VISION_CONFIG.model}")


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

    import services.vision as vision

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
        "reference_images": f"{len(vision.REF_GOOD)} good, {len(vision.REF_DEFECT)} defect",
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
