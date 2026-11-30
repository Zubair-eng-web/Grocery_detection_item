"""Smoke test: har GET endpoint (bina path parameter) 500 error na de."""
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def _get_paths():
    spec = client.get("/openapi.json").json()
    out = []
    for path, methods in spec["paths"].items():
        if "get" in methods and "{" not in path:
            out.append(path)
    return sorted(out)


def test_all_get_endpoints_no_server_error():
    failures = []
    checked = 0
    for path in _get_paths():
        try:
            r = client.get(path)
        except Exception as exc:  # noqa
            failures.append(f"{path} -> EXCEPTION {exc!r}")
            continue
        checked += 1
        if r.status_code >= 500:
            failures.append(f"{path} -> {r.status_code} {r.text[:200]}")
    print(f"\nChecked {checked} GET endpoints")
    assert not failures, "Server errors:\n" + "\n".join(failures)


def test_openapi_has_all_modules():
    paths = " ".join(_get_paths())
    for name in ["dashboard", "inventory", "products", "shopping", "expiry",
                 "freshness", "waste", "prices", "nutrition", "analytics"]:
        assert name in paths, f"{name} endpoint missing"