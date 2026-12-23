"""Habillage web : page de connexion MaintiDoc et fichiers statiques (polices, styles, logo).

L'authentification reste celle de Gradio : la page envoie le formulaire a sa route /login,
qui appelle check_login et pose le cookie. Ce module ne decide jamais qui est connecte.
"""
import asyncio
import logging
import os
import tempfile
from pathlib import Path

from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response

from maintidoc_anass.security import users

STATIC = Path(__file__).with_name("static")
ASSETS = Path(__file__).resolve().parents[3] / "assets"
FAVICON = str(ASSETS / "logo_icon.png")
PREFIX = "/md-assets/"
DICTATION = "/md-transcribe"
MONITORING = "/md-monitoring"
MAX_AUDIO_BYTES = 6 * 1024 * 1024
log = logging.getLogger("maintidoc.web")
_stt_lock = asyncio.Lock()

# Liste fermee : aucun autre fichier du disque ne peut etre demande par cette route.
FILES = {
    path.name: path
    for path in (
        STATIC / "tokens.css", STATIC / "app.css", STATIC / "app.js",
        ASSETS / "logo_full.png", ASSETS / "logo_full_dark.png", ASSETS / "logo_icon.png",
        *sorted((ASSETS / "fonts").glob("*.woff2")),
    )
}
HEAD = (
    f'<link rel="stylesheet" href="{PREFIX}tokens.css">'
    f'<link rel="stylesheet" href="{PREFIX}app.css">'
    f'<script defer src="{PREFIX}app.js"></script>'
)


def _username(request: Request) -> str | None:
    """Meme lecture du cookie que Gradio (App.get_current_user)."""
    app = request.scope["app"]
    token = request.cookies.get(f"access-token-{app.cookie_id}") or request.cookies.get(
        f"access-token-unsecure-{app.cookie_id}")
    return app.tokens.get(token)


def _signed_in(request: Request) -> bool:
    return _username(request) is not None


async def _monitoring(request: Request) -> Response:
    """Page de surveillance : role responsable seulement, relu en base."""
    name = _username(request)
    user = users.get_user(name) if name else None
    if user is None:
        return RedirectResponse("/")
    if user.role != "responsable":
        return HTMLResponse("Accès réservé au responsable.", status_code=403)
    from maintidoc_anass.interface import monitoring_page

    page = await run_in_threadpool(monitoring_page.render)
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


async def _dictation(request: Request) -> JSONResponse:
    """Audio du micro -> texte (Whisper local). Reserve aux utilisateurs connectes."""
    if not _signed_in(request):
        return JSONResponse({"error": "session"}, status_code=401)
    if not request.headers.get("content-type", "").startswith("audio/"):
        return JSONResponse({"error": "format"}, status_code=415)
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_AUDIO_BYTES:
            return JSONResponse({"error": "trop long"}, status_code=413)
    try:
        async with _stt_lock:  # une transcription a la fois : le processeur est partage
            text = await run_in_threadpool(_transcribe, bytes(data))
    except Exception:
        log.exception("dictee : transcription impossible")
        return JSONResponse({"error": "transcription"}, status_code=500)
    return JSONResponse({"text": text})


def _transcribe(data: bytes) -> str:
    from maintidoc_anass.interface import listen  # charge seulement a la premiere dictee

    handle, name = tempfile.mkstemp(suffix=".audio")
    path = Path(name)
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
        return listen.transcribe(path)
    finally:
        path.unlink(missing_ok=True)  # l'audio n'est jamais conserve


class ShellMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "POST" and scope["path"] == DICTATION:
            response = await _dictation(Request(scope, receive))
            return await response(scope, receive, send)
        if scope["type"] == "http" and scope["method"] == "GET" and scope["path"] == MONITORING:
            response = await _monitoring(Request(scope))
            return await response(scope, receive, send)
        if scope["type"] == "http" and scope["method"] in ("GET", "HEAD"):
            path = scope["path"]
            response = None
            if path.startswith(PREFIX):
                file = FILES.get(path.removeprefix(PREFIX))
                if file is not None:
                    cache = "public, max-age=604800" if file.suffix == ".woff2" else "no-cache"
                    response = FileResponse(file, headers={"Cache-Control": cache})
            elif path == "/" and not _signed_in(Request(scope)):
                response = FileResponse(STATIC / "login.html", headers={"Cache-Control": "no-store"})
            if response is not None:
                return await response(scope, receive, send)
        await self.app(scope, receive, send)


def launch_options(kwargs: dict) -> dict:
    """Ajoute l'habillage aux options de demo.launch(), sans toucher a l'authentification."""
    app_kwargs = dict(kwargs.get("app_kwargs") or {})
    app_kwargs["middleware"] = [*app_kwargs.get("middleware", []), Middleware(ShellMiddleware)]
    return {**kwargs, "app_kwargs": app_kwargs, "favicon_path": FAVICON, "head": HEAD,
            "footer_links": [], "ssr_mode": False}
