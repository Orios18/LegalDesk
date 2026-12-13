"""US4: no /api route may skip ``require(action)`` (T055, constitution III)."""

from fastapi.routing import APIRoute

from app.main import API_PREFIX, ROUTERS

PUBLIC = {("POST", "/api/auth/login"), ("GET", "/api/health")}


def _routes() -> list[tuple[str, str, APIRoute]]:
    out = []
    for router in ROUTERS:
        for route in router.routes:
            assert isinstance(route, APIRoute), route
            for method in route.methods:
                out.append((method, API_PREFIX + route.path, route))
    return out


def _actions(dependant) -> list[str]:  # noqa: ANN001
    found = []
    for dep in dependant.dependencies:
        action = getattr(dep.call, "legaldesk_action", None)
        if action is not None:
            found.append(str(action))
        found.extend(_actions(dep))
    return found


def test_the_walk_finds_the_routes():
    # Guards against this test passing vacuously (it once did, when routes were not found).
    assert len(_routes()) >= 14


def test_every_api_route_declares_a_required_action():
    unguarded = [
        f"{method} {path}"
        for method, path, route in _routes()
        if (method, path) not in PUBLIC and not _actions(route.dependant)
    ]
    assert unguarded == []


def test_public_routes_exist():
    assert PUBLIC <= {(m, p) for m, p, _ in _routes()}


def test_app_serves_the_same_paths(client):
    spec = client.get("/api/openapi.json").json()["paths"]
    served = {(m.upper(), p) for p, ops in spec.items() for m in ops}
    assert served == {(m, p) for m, p, _ in _routes()}
