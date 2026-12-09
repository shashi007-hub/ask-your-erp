"""/api/auth: login (rate limited, no CSRF — there is no session yet), logout, me."""

from fastapi import APIRouter, Request, Response

from erp_ask.api.deps import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    ContainerDep,
    CsrfPrincipalDep,
    PrincipalDep,
)
from erp_ask.api.schemas.auth import LoginRequest, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(
    body: LoginRequest, request: Request, response: Response, container: ContainerDep
) -> UserOut:
    container.login_limiter.hit(request.client.host if request.client else "unknown")
    result = await container.auth.login(body.username, body.password)
    secure = container.settings.cookie_secure
    max_age = container.settings.session_ttl_minutes * 60
    response.set_cookie(
        SESSION_COOKIE,
        result.session_token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    # Readable by the frontend so it can echo it in X-CSRF-Token.
    response.set_cookie(
        CSRF_COOKIE,
        result.csrf_token,
        max_age=max_age,
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
    )
    return UserOut.of(result.user)


@router.post("/logout", status_code=204)
async def logout(principal: CsrfPrincipalDep, container: ContainerDep) -> Response:
    await container.auth.logout(principal)
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return response


@router.get("/me")
async def me(principal: PrincipalDep) -> UserOut:
    return UserOut.of(principal.user)
