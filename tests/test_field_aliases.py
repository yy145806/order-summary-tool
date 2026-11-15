import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from core.reader import CONFIG_PATH, load_field_config, normalize_header, recognize_fields


def test_alias_config_loads_expected_fields():
    config = load_field_config()
    assert set(config) == {"订单号", "下单日期", "金额", "商品名称", "平台", "退款/状态"}
    assert len(config["订单号"]) >= 5
    assert CONFIG_PATH.exists()


def test_header_normalization():
    assert normalize_header("  实付金额（元） ") == "实付金额"
    assert normalize_header("Ｏｒｄｅｒ＿ＩＤ") == "order_id"


def test_exact_match_precedes_contains_match():
    result = recognize_fields(["订单金额", "实付金额"])
    assert result["金额"] == "实付金额"


def test_contains_match_and_alias_order():
    result = recognize_fields(["买家实付金额（元）", "商品标题文本"])
    assert result["金额"] == "买家实付金额（元）"
    assert result["商品名称"] == "商品标题文本"
