"""/api/auth: guest entry and login (rate limited, no CSRF: no session yet), logout, me."""

from fastapi import APIRouter, Request, Response

from erp_ask.api.client_ip import client_key
from erp_ask.api.deps import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    ContainerDep,
    CsrfPrincipalDep,
    PrincipalDep,
)
from erp_ask.api.schemas.auth import LoginRequest, UserOut
from erp_ask.auth.service import LoginResult
from erp_ask.settings import Settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(
    body: LoginRequest, request: Request, response: Response, container: ContainerDep
) -> UserOut:
    container.login_limiter.hit(client_key(request))
    result = await container.auth.login(body.username, body.password)
    _set_cookies(response, result, container.settings)
    return UserOut.of(result.user)


@router.post("/guest")
async def guest(request: Request, response: Response, container: ContainerDep) -> UserOut:
    """A private guest account for a visitor; the app calls this instead of showing a login."""
    container.guest_limiter.hit(client_key(request))
    result = await container.guests.enter()
    _set_cookies(response, result, container.settings)
    return UserOut.of(result.user)


@router.post("/logout", status_code=204)
async def logout(principal: CsrfPrincipalDep, container: ContainerDep) -> Response:
    await container.auth.logout(principal)
    response = Response(status_code=204)
    for name in (SESSION_COOKIE, CSRF_COOKIE):
        response.delete_cookie(name, path=container.settings.cookie_path)
    return response


@router.get("/me")
async def me(principal: PrincipalDep) -> UserOut:
    return UserOut.of(principal.user)


def _set_cookies(response: Response, result: LoginResult, settings: Settings) -> None:
    # The CSRF cookie is readable by the frontend so it can echo it in X-CSRF-Token.
    for name, value, httponly in (
        (SESSION_COOKIE, result.session_token, True),
        (CSRF_COOKIE, result.csrf_token, False),
    ):
        response.set_cookie(
            name, value, max_age=result.max_age_s, httponly=httponly,
            secure=settings.cookie_secure, samesite="lax", path=settings.cookie_path,
        )  # fmt: skip
