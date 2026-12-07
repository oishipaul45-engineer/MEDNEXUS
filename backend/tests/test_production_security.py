import importlib.util
import sys
from unittest.mock import patch
from fastapi import FastAPI
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory, request):
    root = Path(__file__).resolve().parents[2]
    folder = tmp_path_factory.mktemp("deployment")
    (folder / "web").mkdir()
    (folder / "web" / "index.html").write_text("MEDNEXUS")
    source = (root / "deploy.py").read_text(encoding="utf-8-sig")
    target = folder / "deploy.py"
    target.write_text(source, encoding="utf-8")

    spec = importlib.util.spec_from_file_location(
        "production_security_test", target
    )
    module = importlib.util.module_from_spec(spec)
    isolated_app = FastAPI()

    @isolated_app.get("/api/v1/health")
    def health():
        return {"status": "ok"}

    with patch("app.main.app", isolated_app):
        spec.loader.exec_module(module)
    with TestClient(module.app) as test_client:
        yield test_client


def test_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers[
        "content-security-policy"
    ]


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_public_api_read_only(client, method):
    response = client.request(method, "/api/v1/health")
    assert response.status_code == 403
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"


def test_oversized_request(client):
    response = client.get("/api/v1/health?q=" + "a" * 2200)
    assert response.status_code == 414


def test_api_cache_policy(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"


def test_permissions_policy(client):
    response = client.get("/")
    policy = response.headers["permissions-policy"]
    assert "camera=()" in policy
    assert "microphone=()" in policy
    assert "geolocation=()" in policy


def test_referrer_policy(client):
    response = client.get("/")
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_rate_limit(client):
    path = "/api/v1/intelligence/security-test"
    responses = [client.get(path) for _ in range(21)]
    assert responses[-1].status_code == 429
    assert responses[-1].headers["retry-after"] == "60"
    assert responses[-1].headers["cache-control"] == "no-store"


def test_error_response_security(client):
    response = client.get("/nonexistent-page")
    assert response.status_code == 404
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
