"""Обмеження частоти запитів у пам'яті процесу. Для одного екземпляра цього досить; для кількох потрібен Redis."""
import re
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse

from app.shared.config import get_settings

WINDOW = 60
# запити, які викликають модель і коштують грошей
_PAID = re.compile(
    r"/(chat|research|research/literature|pipeline/run|audit/run|pilot|assess|analyze|check"
    r"|clarify|materials|meeting|objections|book/checks|book/people|book/propositions)$"
)
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def allow(bucket: str, client: str, limit: int, now: float | None = None) -> bool:
    now = time.monotonic() if now is None else now
    q = _hits[(bucket, client)]
    while q and now - q[0] >= WINDOW:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


async def rate_limit(request: Request, call_next):
    st = get_settings()
    path, client = request.url.path, request.client.host if request.client else "?"
    if request.method == "POST":
        ok = True
        if path == "/api/auth/login":
            ok = allow("login", client, st.rate_login)
        elif _PAID.search(path):
            ok = allow("paid", client, st.rate_paid)
        if not ok:
            return JSONResponse({"detail": "Забагато запитів. Спробуйте за хвилину."}, status_code=429, headers={"Retry-After": str(WINDOW)})
    return await call_next(request)
