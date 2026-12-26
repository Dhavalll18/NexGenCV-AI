"""Bounded, process-local fixed-resource guards (not a distributed gateway)."""
from collections import deque
from threading import Lock
from time import monotonic
from fastapi import HTTPException

class SlidingLimit:
    def __init__(self, capacity, window=60):
        self.capacity, self.window = capacity, window
        self.events, self.lock = deque(), Lock()

    def check(self):
        with self.lock:
            now = monotonic()
            while self.events and now - self.events[0] >= self.window:
                self.events.popleft()
            if len(self.events) >= self.capacity:
                raise HTTPException(429, "Too many requests. Please try again shortly.", headers={"Retry-After":str(self.window)})
            self.events.append(now)

def add_security(app, max_body):
    @app.middleware("http")
    async def protect(request, call_next):
        from starlette.responses import JSONResponse
        length = request.headers.get("content-length")
        if length is not None:
            try:
                if int(length) > max_body or int(length) < 0:
                    return JSONResponse({"detail":"Request body too large"}, status_code=413)
            except ValueError:
                return JSONResponse({"detail":"Invalid Content-Length"}, status_code=400)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response
