"""API REST + interface web de la calculatrice."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from calculator import Calculator

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="Calculator API",
    description="API de calculatrice simple (+, -, *, /)",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

calc = Calculator()

Operation = Literal["add", "subtract", "multiply", "divide"]

OPERATIONS = {
    "add": calc.add,
    "subtract": calc.subtract,
    "multiply": calc.multiply,
    "divide": calc.divide,
}


class CalculationRequest(BaseModel):
    a: float
    b: float
    operation: Operation


class CalculationResponse(BaseModel):
    a: float
    b: float
    operation: str
    result: float


def compute(operation: str, a: float, b: float) -> CalculationResponse:
    try:
        result = OPERATIONS[operation](a, b)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return CalculationResponse(a=a, b=b, operation=operation, result=result)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", tags=["monitoring"])
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/calculate", response_model=CalculationResponse, tags=["calcul"])
def calculate(req: CalculationRequest) -> CalculationResponse:
    return compute(req.operation, req.a, req.b)


@app.get("/api/{operation}", response_model=CalculationResponse, tags=["calcul"])
def calculate_get(operation: Operation, a: float, b: float) -> CalculationResponse:
    return compute(operation, a, b)
