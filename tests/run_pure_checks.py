"""不依赖 pytest 的基础纯函数冒烟检查。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from core.reader import normalize_header, recognize_fields


def main() -> None:
    assert normalize_header(" 实付金额（元） ") == "实付金额"
    mapping = recognize_fields(["订单编号", "实付金额（元）", "商品标题"])
    assert mapping["订单号"] == "订单编号"
    assert mapping["金额"] == "实付金额（元）"
    assert mapping["商品名称"] == "商品标题"
    print("pure checks passed")


if __name__ == "__main__":
    main()
