import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from core.reader import recognize_fields


def test_configured_aliases_and_normalization():
    result = recognize_fields([" 订单编号 ", "实付金额（元）", "商品标题", "来源平台"])
    assert result["订单号"] == " 订单编号 "
    assert result["金额"] == "实付金额（元）"
    assert result["商品名称"] == "商品标题"
    assert result["平台"] == "来源平台"
