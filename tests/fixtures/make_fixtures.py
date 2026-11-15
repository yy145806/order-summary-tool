"""生成测试用 Excel fixture。生成后的 xlsx 文件提交到仓库，测试不依赖本脚本运行。"""
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).parent


def main() -> None:
    pd.DataFrame([
        {"订单号": "S000", "下单日期": "2026-11-01", "金额": 10.0, "商品名称": "商品0", "平台": "平台A"},
        *[{"订单号": f"S{i:03d}", "下单日期": "2026-11-01", "金额": 10.0 + i, "商品名称": f"商品{i}", "平台": "平台A"} for i in range(1, 13)],
    ]).to_excel(ROOT / "orders_split_rows.xlsx", index=False)
    pd.DataFrame([
        {"订单号": "R001", "下单日期": "2026-11-02", "金额": -50, "商品名称": "蓝牙耳机", "平台": "平台A", "订单状态": "已退款"},
        {"订单号": "R002", "下单日期": "2026-11-02", "金额": 99, "商品名称": "手机支架", "平台": "平台A", "订单状态": "已完成"},
    ]).to_excel(ROOT / "orders_refund.xlsx", index=False)
    rows = [{"订单编号": f"C{i:03d}", "下单时间": "2026-11-03", "实付金额": 10 + i, "商品标题": f"商品{i}", "订单状态": "已完成"} for i in range(13)]
    rows[2]["实付金额"] = "待付款"
    rows[3]["实付金额"] = None
    rows[4]["实付金额"] = "1,23"
    rows[5]["实付金额"] = "￥99.90"
    rows[6]["实付金额"] = "100元左右"
    pd.DataFrame(rows).to_excel(ROOT / "orders_cleaning_cases.xlsx", index=False)


if __name__ == "__main__":
    main()
