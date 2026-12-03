import pytest
from fastapi.testclient import TestClient

from app import app
from calculator import Calculator

calc = Calculator()
client = TestClient(app)


# ---------- Tests unitaires : logique ----------

def test_add():
    assert calc.add(10, 5) == 15


def test_subtract():
    assert calc.subtract(10, 5) == 5


def test_multiply():
    assert calc.multiply(10, 5) == 50


def test_divide():
    assert calc.divide(10, 5) == 2


def test_divide_by_zero():
    with pytest.raises(ValueError):
        calc.divide(10, 0)


# ---------- Tests API ----------

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_index_page():
    r = client.get("/")
    assert r.status_code == 200
    assert "Calculatrice" in r.text


@pytest.mark.parametrize("op,expected", [
    ("add", 15), ("subtract", 5), ("multiply", 50), ("divide", 2),
])
def test_api_post(op, expected):
    r = client.post("/api/calculate", json={"a": 10, "b": 5, "operation": op})
    assert r.status_code == 200
    assert r.json()["result"] == expected


def test_api_get():
    r = client.get("/api/multiply", params={"a": 3, "b": 4})
    assert r.status_code == 200
    assert r.json()["result"] == 12


def test_api_divide_by_zero():
    r = client.post("/api/calculate", json={"a": 1, "b": 0, "operation": "divide"})
    assert r.status_code == 400


def test_api_invalid_operation():
    r = client.post("/api/calculate", json={"a": 1, "b": 2, "operation": "power"})
    assert r.status_code == 422
