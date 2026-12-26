"""FastAPI dependencies. Routers get services from here; tests override these functions."""

from typing import Annotated, cast

from fastapi import Depends, Header, Request

from erp_ask.auth.csrf import check_csrf
from erp_ask.auth.service import Principal
from erp_ask.container import Container
from erp_ask.domain.errors import ForbiddenError
from erp_ask.services.health import HealthService

SESSION_COOKIE = "session"
CSRF_COOKIE = "csrf_token"


def get_container(request: Request) -> Container:
    return cast(Container, request.app.state.container)


ContainerDep = Annotated[Container, Depends(get_container)]


def get_health_service(request: Request) -> HealthService:
    return get_container(request).health


async def current_principal(request: Request, container: ContainerDep) -> Principal:
    """401 unless the session cookie maps to an active session."""
    return await container.auth.authenticate(request.cookies.get(SESSION_COOKIE))


PrincipalDep = Annotated[Principal, Depends(current_principal)]


async def csrf_protected(
    request: Request,
    container: ContainerDep,
    principal: PrincipalDep,
    x_csrf_token: Annotated[str | None, Header()] = None,
) -> Principal:
    """For POST/PUT/DELETE: logged in AND a valid X-CSRF-Token header."""
    check_csrf(
        container.tokens, principal.session_id, request.cookies.get(CSRF_COOKIE), x_csrf_token
    )
    return principal


CsrfPrincipalDep = Annotated[Principal, Depends(csrf_protected)]


def require_admin(principal: PrincipalDep) -> Principal:
    if not principal.user.is_admin:
        raise ForbiddenError("Only an admin can do this.")
    return principal


async def admin_csrf_protected(principal: CsrfPrincipalDep) -> Principal:
    return require_admin(principal)


AdminDep = Annotated[Principal, Depends(require_admin)]
AdminCsrfDep = Annotated[Principal, Depends(admin_csrf_protected)]
