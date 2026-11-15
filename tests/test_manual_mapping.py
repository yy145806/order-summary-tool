import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1]))
from core.reader import apply_manual_mapping, mapping_status, read_uploaded_files


def test_missing_fields_returns_needs_mapping():
    sheets = read_uploaded_files([Path(__file__).parent / "fixtures" / "orders_split_rows.xlsx"])
    sheet = sheets[0]
    sheet.field_matches.pop("金额", None)
    status = mapping_status(sheet)
    assert status["status"] == "needs_mapping"
    assert "金额" in status["missing_fields"]
    assert status["source_headers"] == sheet.headers


def test_apply_manual_mapping_renames_selected_columns():
    source = pd.DataFrame({"主订单号": ["A1"], "产品名": ["键盘"]})
    result = apply_manual_mapping(source, {"订单号": "主订单号", "商品名称": "产品名"})
    assert list(result.columns) == ["订单号", "商品名称"]
    assert result.iloc[0].to_dict() == {"订单号": "A1", "商品名称": "键盘"}
