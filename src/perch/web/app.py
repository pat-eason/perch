"""The dashboard: server-rendered pages for clips, activity, system health and the account."""

from __future__ import annotations

import json
import logging
import math
import sqlite3
import time
from collections import Counter
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Iterator, Protocol
from urllib.parse import quote, urlparse

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from .. import __version__, spaces, system
from ..clips import CLIP_FILES, CONTENT_TYPES, META_FILE, Storage, count_clips, delete_clip, get_clip, is_valid_name, list_clips
from ..db import connect, db_path
from ..settings import Settings, load_settings
from .auth import (
    DEFAULT_PASSWORD,
    MIN_PASSWORD_LENGTH,
    LoginLimiter,
    SessionSigner,
    ensure_default_user,
    get_user,
    hash_password,
    load_secret_key,
    session_version,
    set_password,
    verify_password,
)

log = logging.getLogger(__name__)

HERE = Path(__file__).parent
COOKIE = "perch_session"
PAGE_SIZE = 48
TIME_FMT = "%b %-d, %Y, %-I:%M:%S %p"
# Checked when a username doesn't exist, so a wrong username takes as long as a wrong password.
_DUMMY_HASH = hash_password("not-a-real-password")


class SimControls(Protocol):
    """What the simulator exposes to the dashboard."""

    endpoint: str
    bucket: str

    def trigger_bird(self) -> str: ...


class NotAuthenticated(Exception):
    pass


def fmt_duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    s = int(round(seconds))
    if s < 60:
        return f"{s} s"
    m, s = divmod(s, 60)
    if m < 60:
        return f"{m} min {s:02d} s"
    h, m = divmod(m, 60)
    if h < 48:
        return f"{h} h {m:02d} min"
    return f"{h // 24} days"


def fmt_bytes(n: float | None) -> str:
    if n is None:
        return "—"
    for unit in ("bytes", "KB", "MB", "GB"):
        if abs(n) < 1000 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "bytes" else f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} TB"


def safe_next(target: str | None) -> str:
    """Only allow redirects to paths on this site."""
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return "/"
    return target


def create_app(
    data_dir: Path,
    *,
    sim: SimControls | None = None,
    client_factory: Callable[[Settings], Any] = spaces.make_client,
) -> FastAPI:
    data_dir = Path(data_dir)
    storage = Storage(data_dir)
    storage.ensure()
    db_file = db_path(data_dir)
    with closing(connect(db_file)) as conn:
        ensure_default_user(conn)
    signer = SessionSigner(load_secret_key(data_dir))
    limiter = LoginLimiter()
    templates = Jinja2Templates(directory=str(HERE / "templates"))
    templates.env.filters["duration"] = fmt_duration
    templates.env.filters["filesize"] = fmt_bytes

    app = FastAPI(title="Perch", docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")
    app.state.sim = sim

    # -- plumbing --------------------------------------------------------------

    def get_conn() -> Iterator[sqlite3.Connection]:
        conn = connect(db_file, migrate=False)
        try:
            yield conn
        finally:
            conn.close()

    def session_user(request: Request, conn: sqlite3.Connection) -> sqlite3.Row | None:
        parsed = signer.verify(request.cookies.get(COOKIE))
        if parsed:
            user = get_user(conn, parsed[0])
            if user is not None and session_version(user) == parsed[1]:
                return user
        return None

    def current_user(request: Request, conn: sqlite3.Connection = Depends(get_conn)) -> sqlite3.Row:
        user = session_user(request, conn)
        if user is None:
            raise NotAuthenticated()
        return user

    def render(
        request: Request,
        name: str,
        *,
        user: sqlite3.Row | None,
        settings: Settings,
        status: int = 200,
        **context: Any,
    ) -> Response:
        def fmt_time(ts: float | None, fmt: str = TIME_FMT) -> str:
            return settings.local_time(ts).strftime(fmt) if ts else "—"

        return templates.TemplateResponse(
            request,
            name,
            {
                "user": user,
                "sim": app.state.sim,
                "settings": settings,
                "fmt_time": fmt_time,
                "version": __version__,
                **context,
            },
            status_code=status,
        )

    def set_session(response: Response, request: Request, user: sqlite3.Row) -> None:
        response.set_cookie(
            COOKIE,
            signer.sign(user["username"], session_version(user)),
            max_age=int(signer.max_age_s),
            httponly=True,
            samesite="lax",
            secure=request.url.scheme == "https",
        )

    def clip_or_404(conn: sqlite3.Connection, name: str) -> sqlite3.Row:
        row = get_clip(conn, name) if is_valid_name(name) else None
        if row is None:
            raise HTTPException(404, "There's no clip with that name.")
        return row

    @app.exception_handler(NotAuthenticated)
    async def to_login(request: Request, exc: NotAuthenticated) -> Response:
        target = "/"
        if request.method == "GET":
            target = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        return RedirectResponse(f"/login?next={quote(target)}", status_code=303)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> Response:
        if "text/html" not in request.headers.get("accept", ""):
            return PlainTextResponse(str(exc.detail), status_code=exc.status_code)
        return templates.TemplateResponse(
            request,
            "error.html",
            {"user": None, "sim": None, "status": exc.status_code, "detail": exc.detail, "version": __version__},
            status_code=exc.status_code,
        )

    @app.middleware("http")
    async def same_origin_posts(request: Request, call_next):
        # Session cookies are SameSite=Lax; this also refuses form posts from other sites.
        if request.method == "POST":
            origin = request.headers.get("origin")
            if origin is not None and urlparse(origin).netloc != request.headers.get("host"):
                return PlainTextResponse("Cross-site request refused.", status_code=403)
        return await call_next(request)

    # -- login -------------------------------------------------------------------

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        return {"ok": True, "version": __version__}

    @app.get("/login", response_class=HTMLResponse)
    def login_page(request: Request, next: str = "/", conn: sqlite3.Connection = Depends(get_conn)) -> Response:
        if session_user(request, conn) is not None:
            return RedirectResponse(safe_next(next), status_code=303)
        return render(request, "login.html", user=None, settings=load_settings(conn), next=safe_next(next))

    @app.post("/login")
    def login(
        request: Request,
        username: str = Form(""),
        password: str = Form(""),
        next: str = Form("/"),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> Response:
        settings = load_settings(conn)
        client = request.client.host if request.client else "unknown"
        page = {"user": None, "settings": settings, "next": safe_next(next), "username": username}
        if not limiter.allowed(client):
            return render(
                request, "login.html", status=429, error="Too many failed attempts. Wait a few minutes and try again.", **page
            )
        user = get_user(conn, username)
        if not verify_password(password, user["password_hash"] if user else _DUMMY_HASH) or user is None:
            limiter.record_failure(client)
            return render(request, "login.html", status=401, error="Wrong username or password.", **page)
        limiter.reset(client)
        response = RedirectResponse(safe_next(next), status_code=303)
        set_session(response, request, user)
        return response

    @app.post("/logout")
    def logout() -> Response:
        response = RedirectResponse("/login", status_code=303)
        response.delete_cookie(COOKIE)
        return response

    # -- clips -------------------------------------------------------------------

    @app.get("/", response_class=HTMLResponse)
    def clips_page(
        request: Request,
        day: str | None = None,
        page: int = 1,
        user: sqlite3.Row = Depends(current_user),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> Response:
        settings = load_settings(conn)
        today = settings.local_time(time.time()).date()
        start = end = None
        day_date: date | None = None
        if day:
            try:
                day_date = date.fromisoformat(day)
            except ValueError:
                raise HTTPException(400, "Dates look like 2026-12-19.") from None
            start = settings.local_midnight(day_date.year, day_date.month, day_date.day)
            following = day_date + timedelta(days=1)
            end = settings.local_midnight(following.year, following.month, following.day)
        page = max(page, 1)
        total = count_clips(conn, start=start, end=end)
        rows = list_clips(conn, start=start, end=end, limit=PAGE_SIZE, offset=(page - 1) * PAGE_SIZE)
        return render(
            request,
            "clips.html",
            user=user,
            settings=settings,
            nav="clips",
            clips=rows,
            total=total,
            page=page,
            pages=max(1, math.ceil(total / PAGE_SIZE)),
            day=day_date,
            today=today,
            prev_day=(day_date or today) - timedelta(days=1),
            next_day=(day_date + timedelta(days=1)) if day_date and day_date < today else None,
        )

    @app.get("/api/latest")
    def latest_clip(user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
        row = conn.execute("SELECT name FROM clips ORDER BY started_at DESC LIMIT 1").fetchone()
        return {"name": row["name"] if row else None}

    @app.get("/clips/{name}", response_class=HTMLResponse)
    def clip_page(
        request: Request,
        name: str,
        user: sqlite3.Row = Depends(current_user),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> Response:
        return clip_view(request, conn, user, clip_or_404(conn, name))

    def clip_view(
        request: Request, conn: sqlite3.Connection, user: sqlite3.Row, row: sqlite3.Row, error: str | None = None
    ) -> Response:
        name = row["name"]
        meta = None
        try:
            meta = json.loads((storage.clip_dir(name) / META_FILE).read_text())
        except (OSError, ValueError):
            pass
        newer = conn.execute(
            "SELECT name FROM clips WHERE started_at > ? ORDER BY started_at ASC LIMIT 1", (row["started_at"],)
        ).fetchone()
        older = conn.execute(
            "SELECT name FROM clips WHERE started_at < ? ORDER BY started_at DESC LIMIT 1", (row["started_at"],)
        ).fetchone()
        return render(
            request,
            "clip.html",
            user=user,
            settings=load_settings(conn),
            status=502 if error else 200,
            nav="clips",
            clip=row,
            meta=meta,
            local=storage.has_local(name),
            newer=newer["name"] if newer else None,
            older=older["name"] if older else None,
            error=error,
        )

    @app.get("/media/{name}/{filename}")
    def media(
        name: str,
        filename: str,
        download: bool = False,
        user: sqlite3.Row = Depends(current_user),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> Response:
        if filename not in CLIP_FILES:
            raise HTTPException(404, "Not a clip file.")
        row = clip_or_404(conn, name)
        path = storage.clip_dir(name) / filename
        if path.exists():
            return FileResponse(
                path,
                media_type=CONTENT_TYPES[filename],
                filename=f"{name}{path.suffix}" if download else None,
                headers={"Cache-Control": "private, max-age=3600"},
            )
        settings = load_settings(conn)
        if row["remote_prefix"] and settings.spaces_configured():
            client = client_factory(settings)
            return RedirectResponse(spaces.presigned_url(client, settings, row["remote_prefix"] + filename), 307)
        raise HTTPException(404, "This file isn't on the device or in Spaces.")

    @app.post("/clips/{name}/delete")
    def delete(
        request: Request,
        name: str,
        user: sqlite3.Row = Depends(current_user),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> Response:
        row = clip_or_404(conn, name)
        settings = load_settings(conn)
        if row["remote_prefix"]:
            if not settings.spaces_configured():
                return clip_view(request, conn, user, row, "Spaces isn't set up, so the copy there can't be deleted.")
            try:
                spaces.delete_remote(client_factory(settings), settings, row["remote_prefix"])
            except Exception as exc:  # noqa: BLE001 - show any storage error to the user
                log.warning("Couldn't delete %s from Spaces: %s", name, exc)
                return clip_view(request, conn, user, row, f"Couldn't delete the copy in Spaces: {exc}")
        delete_clip(conn, storage, name)
        log.info("Deleted clip %s", name)
        return RedirectResponse("/", status_code=303)

    # -- activity and system --------------------------------------------------------

    @app.get("/activity", response_class=HTMLResponse)
    def activity(
        request: Request,
        days: int = 14,
        user: sqlite3.Row = Depends(current_user),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> Response:
        settings = load_settings(conn)
        days = min(max(days, 1), 90)
        today = settings.local_time(time.time()).date()
        first = today - timedelta(days=days - 1)
        start = settings.local_midnight(first.year, first.month, first.day)
        rows = conn.execute("SELECT started_at, top_species FROM clips WHERE started_at >= ?", (start,)).fetchall()
        per_day = {first + timedelta(days=i): 0 for i in range(days)}
        per_hour = [0] * 24
        species: Counter[str] = Counter()
        for r in rows:
            when = settings.local_time(r["started_at"])
            if when.date() in per_day:
                per_day[when.date()] += 1
            per_hour[when.hour] += 1
            if r["top_species"]:
                species[r["top_species"]] += 1
        total = len(rows)
        return render(
            request,
            "activity.html",
            user=user,
            settings=settings,
            nav="activity",
            days=days,
            total=total,
            per_day=list(per_day.items()),
            per_hour=per_hour,
            max_day=max(per_day.values(), default=0),
            max_hour=max(per_hour),
            busiest_hour=max(range(24), key=per_hour.__getitem__) if total else None,
            species=species.most_common(10),
            identified=sum(species.values()),
        )

    @app.get("/system", response_class=HTMLResponse)
    def system_page(
        request: Request, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
    ) -> Response:
        settings = load_settings(conn)
        free, total = storage.disk_usage()
        stats = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(upload_status = 'uploaded'), 0) AS uploaded,
                   COALESCE(SUM(upload_status = 'pending'), 0) AS pending,
                   COALESCE(SUM(upload_status = 'pending' AND upload_attempts > 0), 0) AS retrying,
                   COALESCE(SUM(CASE WHEN local_deleted_at IS NULL THEN size_bytes ELSE 0 END), 0) AS local_bytes,
                   COALESCE(SUM(local_deleted_at IS NOT NULL), 0) AS remote_only,
                   COALESCE(SUM(id_status = 'pending'), 0) AS id_pending,
                   MAX(started_at) AS newest,
                   MIN(started_at) AS oldest
            FROM clips
            """
        ).fetchone()
        last_error = conn.execute(
            "SELECT name, upload_error FROM clips WHERE upload_status = 'pending' AND upload_error IS NOT NULL"
            " ORDER BY started_at DESC LIMIT 1"
        ).fetchone()
        flags = system.throttled()
        return render(
            request,
            "system.html",
            user=user,
            settings=settings,
            nav="system",
            stats=stats,
            last_error=last_error,
            disk_free=free,
            disk_total=total,
            cpu_temp=system.cpu_temp_c(),
            load=system.load_1m(),
            memory=system.memory_mb(),
            uptime=system.uptime_s(),
            throttled=system.describe_throttled(flags),
            throttle_checked=flags is not None,
            wifi=system.wifi(),
            clock_synced=system.clock_synced(),
            data_dir=str(data_dir),
            settings_table=settings.public_dict(),
        )

    # -- account ------------------------------------------------------------------

    @app.get("/account", response_class=HTMLResponse)
    def account_page(
        request: Request, user: sqlite3.Row = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
    ) -> Response:
        return render(request, "account.html", user=user, settings=load_settings(conn), nav="account")

    @app.post("/account/password")
    def change_password(
        request: Request,
        current: str = Form(""),
        new: str = Form(""),
        confirm: str = Form(""),
        user: sqlite3.Row = Depends(current_user),
        conn: sqlite3.Connection = Depends(get_conn),
    ) -> Response:
        settings = load_settings(conn)
        error = None
        if not verify_password(current, user["password_hash"]):
            error = "Your current password is wrong."
        elif len(new) < MIN_PASSWORD_LENGTH:
            error = f"Use at least {MIN_PASSWORD_LENGTH} characters."
        elif new == DEFAULT_PASSWORD:
            error = "Pick something other than the default password."
        elif new != confirm:
            error = "The new passwords don't match."
        if error:
            return render(request, "account.html", user=user, settings=settings, nav="account", status=400, error=error)
        set_password(conn, user["username"], new)
        user = get_user(conn, user["username"])
        response = render(request, "account.html", user=user, settings=settings, nav="account", message="Password changed.")
        set_session(response, request, user)
        return response

    # -- simulator ------------------------------------------------------------------

    @app.post("/sim/bird")
    def sim_bird(request: Request, user: sqlite3.Row = Depends(current_user)) -> Response:
        if app.state.sim is None:
            raise HTTPException(404, "Not running in simulation mode.")
        app.state.sim.trigger_bird()
        referer = urlparse(request.headers.get("referer", ""))
        back = referer.path if referer.netloc == request.headers.get("host") else "/"
        return RedirectResponse(safe_next(back), status_code=303)

    return app
