"""汇总统计与 Excel 导出。"""
from __future__ import annotations

from io import BytesIO
from copy import copy
from zipfile import ZipFile, ZIP_DEFLATED
import json
from datetime import datetime
import pandas as pd


def build_statistics(data: pd.DataFrame) -> pd.DataFrame:
    """按最终保留明细计算总订单数、有效金额和各平台订单数。"""
    kept = data[(data["处理结果"].eq("保留")) & (~data.get("无效订单", False))] if "处理结果" in data else data
    valid_amount = kept["金额"].notna()
    order_key = kept["平台"].fillna("").astype(str) + "|" + kept["订单号"].fillna("").astype(str)
    valid_order = kept["订单号"].notna() & kept["订单号"].ne("")
    total_orders = order_key[valid_order].nunique()
    total_amount = sum(kept.loc[valid_amount, "金额"], start=0)
    refund_amount = sum(kept.loc[valid_amount & kept["退款行"], "金额"], start=0) if "退款行" in kept else 0
    rows = [
        {"统计项": "总订单数", "数值": int(total_orders), "备注": "按平台+订单号去重计数"},
        {"统计项": "净销售额（已扣除退款）", "数值": total_amount, "备注": "已排除取消、待付款和未付款订单"},
        {"统计项": "其中退款金额", "数值": refund_amount, "备注": "退款行金额合计，已计入有效金额合计"},
        {"统计项": "异常金额行数", "数值": int((~valid_amount).sum()), "备注": "异常行仍保留在明细中"},
        {"统计项": "缺订单号行数", "数值": int((~valid_order).sum()), "备注": "单独报告，不计入订单数"},
        {"统计项": "疑似重复组数", "数值": int(data.loc[data["疑似重复"], "去重键"].nunique()) if "疑似重复" in data else 0, "备注": "按去重键计数"},
        {"统计项": "被剔除行数", "数值": int((data["处理结果"].isin(["删除", "剔除"])).sum()) if "处理结果" in data else 0, "备注": "按本次删除选项统计"},
        {"统计项": "无效订单数（取消/待付款）", "数值": int(data["无效订单"].sum()) if "无效订单" in data else 0, "备注": "保留明细用于追溯，不计入统计"},
    ]
    for platform, group in kept.groupby("平台", dropna=False):
        platform_name = str(platform) if str(platform).strip() else "未识别平台"
        platform_key = group["平台"].fillna("").astype(str) + "|" + group["订单号"].fillna("").astype(str)
        note = "按平台+订单号去重计数" if platform_name != "未识别平台" else "源文件无平台列"
        rows.append({"统计项": f"平台订单数：{platform_name}", "数值": int(platform_key[group["订单号"].notna() & group["订单号"].ne("")].nunique()), "备注": note})
    return pd.DataFrame(rows)


def export_xlsx(data: pd.DataFrame, options: dict[str, object] | None = None) -> bytes:
    """导出汇总明细、统计和处理记录三个工作表，返回 XLSX 字节。"""
    output = BytesIO()
    stats = build_statistics(data)
    detail_columns = [c for c in data.columns if c not in {"商品匹配键", "去重键", "比较组"}]
    records = data[[c for c in ["来源文件", "来源工作表", "来源行号", "处理结果", "处理原因", "疑似重复"] if c in data.columns]]
    amount_detail = data[[c for c in ["订单号", "来源文件", "来源行号", "原始金额", "金额", "金额状态", "金额校验说明"] if c in data.columns]].rename(columns={"金额": "解析金额", "金额校验说明": "异常原因"})
    if options:
        option_rows = pd.DataFrame([{"记录类型": "本次选项", "字段": k, "内容": str(v)} for k, v in options.items()])
        records = pd.concat([option_rows, records.rename(columns={"来源文件": "字段"})], ignore_index=True, sort=False)
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        data[detail_columns].to_excel(writer, sheet_name="汇总明细", index=False)
        stats.to_excel(writer, sheet_name="统计", index=False)
        records.to_excel(writer, sheet_name="处理记录", index=False)
        amount_detail.to_excel(writer, sheet_name="金额校验明细", index=False)
        for sheet in writer.book.worksheets:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            for cell in sheet[1]:
                header_font = copy(cell.font)
                header_font.bold = True
                cell.font = header_font
        detail = writer.book["汇总明细"]
        headers = {cell.value: cell.column for cell in detail[1]}
        if "金额" in headers:
            for cell in detail.iter_cols(min_col=headers["金额"], max_col=headers["金额"], min_row=2):
                for value_cell in cell:
                    value_cell.number_format = "0.00"
    return output.getvalue()

def export_result_zip(data: pd.DataFrame, mappings: dict, version: str = "0.1.0") -> bytes:
    """导出汇总表、异常行、字段映射和处理日志。"""
    output = BytesIO()
    abnormal = data[data["金额异常"].notna() | data["疑似重复"] | data.get("无效订单", False)]
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("汇总表.xlsx", export_xlsx(data))
        buffer = BytesIO(); abnormal.to_excel(buffer, index=False)
        archive.writestr("异常行.xlsx", buffer.getvalue())
        archive.writestr("字段映射.json", json.dumps([{"来源文件": key[0], "来源工作表": key[1], "字段映射": value} for key, value in mappings.items()], ensure_ascii=False, indent=2))
        archive.writestr("处理日志.txt", f"版本号：{version}\n行数：{len(data)}\n生成时间：{datetime.now().isoformat()}\n")
    return output.getvalue()
