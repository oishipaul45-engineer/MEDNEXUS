from pathlib import Path
from collections import OrderedDict, deque
from threading import Lock
from time import monotonic

from fastapi.staticfiles import StaticFiles
from starlette.responses import JSONResponse
from app.main import app

web = Path(__file__).resolve().parent / "web"
hits = OrderedDict()
guard = Lock()

@app.middleware("http")
async def production_guard(request, call_next):
    path = request.url.path
    if path.startswith("/api/"):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            return JSONResponse(
                {"detail": "Public research deployment is read-only."},
                status_code=403,
            )
        if len(str(request.url)) > 2048:
            return JSONResponse({"detail": "Request too long"}, status_code=414)
        if path.startswith("/api/v1/intelligence/"):
            key = request.client.host if request.client else "unknown"
            now = monotonic()
            with guard:
                if key not in hits and len(hits) >= 1024:
                    hits.popitem(last=False)
                queue = hits.setdefault(key, deque())
                hits.move_to_end(key)
                while queue and now - queue[0] >= 60:
                    queue.popleft()
                if len(queue) >= 20:
                    return JSONResponse(
                        {"detail": "Please retry in one minute"},
                        status_code=429,
                        headers={"Retry-After": "60"},
                    )
                queue.append(now)

    response = await call_next(request)
    if path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' blob:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; img-src 'self' data: blob: https:; font-src 'self' data: https:; connect-src 'self' blob: https://fonts.gstatic.com https://cdn.jsdelivr.net https://tpfxplqrcoutczspswjt.supabase.co wss://tpfxplqrcoutczspswjt.supabase.co; worker-src 'self' blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

app.mount("/", StaticFiles(directory=str(web), html=True), name="frontend")
