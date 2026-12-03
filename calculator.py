"""Logique métier de la calculatrice."""


class Calculator:
    """Calculatrice simple : addition, soustraction, multiplication, division."""

    # Additionne deux nombres
    def add(self, a: float, b: float) -> float:
        return a + b

    # Soustrait deux nombres
    def subtract(self, a: float, b: float) -> float:
        return a - b

    # Multiplie deux nombres
    def multiply(self, a: float, b: float) -> float:
        return a * b

    # Divise deux nombres (erreur si division par zéro)
    def divide(self, a: float, b: float) -> float:
        if b == 0:
            raise ValueError("Division par zéro impossible")
        return a / b