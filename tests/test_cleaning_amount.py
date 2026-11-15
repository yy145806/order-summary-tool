from decimal import Decimal
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from core.cleaning import parse_amount

def test_parse_currency_and_spaces():
    assert parse_amount(" ￥ 1,234.50 ") == Decimal("1234.50")
    assert parse_amount("人民币 99.90") == Decimal("99.90")

def test_parse_parentheses_negative():
    assert parse_amount("(50.00)") == Decimal("-50.00")
    assert parse_amount("（50.00）") == Decimal("-50.00")

def test_parse_invalid_values():
    assert parse_amount(None) is None
    assert parse_amount("") is None
    assert parse_amount("--") is None
    assert parse_amount("待定") is None

def test_decimal_precision():
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
