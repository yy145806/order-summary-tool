"""订单数据标准化与校验逻辑。"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable

import pandas as pd

from .fields import REQUIRED_FIELDS
from .reader import SheetData


def parse_amount(value: object) -> Decimal | None:
    """解析金额为 Decimal。空值和无法解析文本返回 None。"""
    if pd.isna(value) or str(value).strip() == "":
        return None
    text = str(value).strip().replace("，", ",").replace("（", "(").replace("）", ")")
    if re.search(r"待付款|待定|约|左右|退款", text):
        return None
    if "," in text and not re.fullmatch(r"[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?", text.replace("人民币", "").replace("￥", "").replace("¥", "").replace("元", "").strip()):
        return None
    negative_parentheses = text.startswith("(") and text.endswith(")")
    normalized = re.sub(r"(人民币|RMB|CNY|¥|￥|元|,|\s)", "", text, flags=re.I)
    if negative_parentheses:
        normalized = normalized[1:-1]
    if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", normalized):
        return None
    try:
        amount = Decimal(normalized.replace(",", "")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except InvalidOperation:
        return None
    return -amount if negative_parentheses else amount


def clean_amount(value: object) -> tuple[Decimal | None, str | None]:
    """清洗金额，返回 Decimal 数值和异常说明。"""
    parsed = parse_amount(value)
    if parsed is not None:
        return parsed, None
    if pd.isna(value) or str(value).strip() == "":
        return None, "金额为空"
    return None, f"金额格式无法确认：{value}"


def _normalize_order(value: object) -> str | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    return str(value).strip()


def normalize_sheet(sheet: SheetData, mapping: dict[str, str | None]) -> pd.DataFrame:
    """按字段映射标准化一个工作表，并添加来源及校验列。"""
    missing = [field for field in REQUIRED_FIELDS if not mapping.get(field)]
    if missing:
        raise ValueError(f"{sheet.file_name}/{sheet.sheet_name} 缺少字段：{', '.join(missing)}")
    frame = sheet.frame.copy()
    result = pd.DataFrame(index=frame.index)
    result["订单号"] = frame[mapping["订单号"]].map(_normalize_order)
    result["下单日期"] = pd.to_datetime(frame[mapping["下单日期"]], errors="coerce")
    result["商品名称"] = frame[mapping["商品名称"]].where(frame[mapping["商品名称"]].notna(), "").astype(str).str.strip()
    amounts = frame[mapping["金额"]].map(clean_amount)
    result["原始金额"] = frame[mapping["金额"]]
    result["金额"] = amounts.map(lambda item: item[0])
    result["金额校验说明"] = amounts.map(lambda item: item[1])
    result["金额异常"] = result["金额校验说明"]
    result["金额状态"] = amounts.map(lambda item: "金额异常" if item[1] else ("退款/负数" if item[0] is not None and item[0] < 0 else "正常"))
    platform_col = mapping.get("平台")
    status_col = mapping.get("退款/状态")
    result["平台"] = frame[platform_col].astype(str).str.strip() if platform_col else ""
    result["退款/状态"] = frame[status_col].astype(str).str.strip() if status_col else ""
    invalid_words = r"已取消|待付款|未付款|交易关闭"
    result["无效订单"] = result["退款/状态"].str.contains(invalid_words, regex=True, na=False)
    result["无效订单原因"] = result["退款/状态"].where(result["无效订单"], "").map(lambda value: f"状态为{value}" if value else "")
    result["日期异常"] = result["下单日期"].isna().map(lambda bad: "日期为空或无法识别" if bad else None)
    result["来源文件"] = sheet.file_name
    result["来源工作表"] = sheet.sheet_name
    result["来源行号"] = frame.index + 2
    result["订单号异常"] = result["订单号"].isna().map(lambda bad: "订单号为空" if bad else None)
    return result.reset_index(drop=True)


def normalize_sheets(sheets: Iterable[SheetData], mappings: dict[tuple[str, str], dict[str, str | None]]) -> pd.DataFrame:
    """合并多个工作表的标准化结果。"""
    frames = [normalize_sheet(sheet, mappings[(sheet.file_name, sheet.sheet_name)]) for sheet in sheets]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
