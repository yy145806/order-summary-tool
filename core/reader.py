"""订单文件读取逻辑，与 Streamlit 界面分离。"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Iterable
import json
import unicodedata

import pandas as pd


SUPPORTED_SUFFIXES = {".xlsx", ".xls", ".csv"}
CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "field_aliases.json"


def load_field_config() -> dict:
    """加载字段别名和平台模板配置。"""
    with CONFIG_PATH.open(encoding="utf-8") as stream:
        return json.load(stream)


@dataclass
class SheetData:
    """一个工作表的读取结果。"""

    file_name: str
    sheet_name: str
    frame: pd.DataFrame
    headers: list[str]
    field_matches: dict[str, str]


def normalize_header(header: object) -> str:
    """标准化表头，统一全角半角、空白、大小写和常见单位后缀。"""
    value = unicodedata.normalize("NFKC", str(header)).replace("\n", "").replace("\r", "")
    value = "".join(value.split()).casefold()
    return value.removesuffix("（元）").removesuffix("(元)").removesuffix("元")


def recognize_fields(headers: list[str]) -> dict[str, str]:
    """先精确匹配，再做唯一的包含匹配。"""
    config = load_field_config()
    aliases = config
    normalized = {normalize_header(h): h for h in headers}
    matches: dict[str, str] = {}
    for standard, field_aliases in aliases.items():
        exact = [normalized[normalize_header(alias)] for alias in field_aliases if normalize_header(alias) in normalized]
        if exact:
            matches[standard] = exact[0]
            continue
        for alias in field_aliases:
            normalized_alias = normalize_header(alias)
            contains = [original for key, original in normalized.items() if normalized_alias in key]
            if contains:
                matches[standard] = contains[0]
                break
    return matches


def mapping_status(sheet: SheetData) -> dict:
    """返回自动识别状态，供界面决定是否显示手动映射向导。"""
    from .fields import REQUIRED_FIELDS

    missing = [field for field in REQUIRED_FIELDS if field not in sheet.field_matches]
    return {
        "status": "needs_mapping" if missing else "ready",
        "missing_fields": missing,
        "detected_mapping": dict(sheet.field_matches),
        "source_headers": list(sheet.headers),
    }


def apply_manual_mapping(df: pd.DataFrame, final_mapping_dict: dict[str, str]) -> pd.DataFrame:
    """按“标准字段 -> 源列名”映射重命名数据列，返回副本。"""
    source_to_standard = {source: standard for standard, source in final_mapping_dict.items() if source}
    return df.rename(columns=source_to_standard).copy()


def _read_excel(source: str | Path | BinaryIO, file_name: str) -> dict[str, pd.DataFrame]:
    """读取一个 Excel 文件的所有工作表，返回“工作表名 -> DataFrame”。"""
    suffix = Path(file_name).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"不支持的文件格式：{file_name}，仅支持 .xlsx 或 .xls")
    if suffix == ".csv":
        for encoding in ("utf-8-sig", "gb18030"):
            if hasattr(source, "seek"):
                source.seek(0)
            try:
                return {"CSV内容": pd.read_csv(source, encoding=encoding, dtype=object)}
            except UnicodeDecodeError:
                continue
        raise ValueError("CSV 编码无法识别，请另存为 UTF-8 CSV")
    if suffix == ".xls":
        try:
            return pd.read_excel(source, sheet_name=None, engine="xlrd")
        except ImportError as exc:
            raise RuntimeError("读取 .xls 需要安装 xlrd：pip install xlrd") from exc
    try:
        return pd.read_excel(source, sheet_name=None, engine="openpyxl")
    except Exception as exc:
        # 有些平台会把 CSV 错误地命名为 .xlsx；明确标记为兼容读取。
        if hasattr(source, "seek"):
            source.seek(0)
        try:
            return {"CSV内容（扩展名错误）": pd.read_csv(source, encoding="utf-8")}
        except Exception:
            raise exc


def read_uploaded_files(files: Iterable[object]) -> list[SheetData]:
    """读取上传文件并保留文件名、工作表名、原始行数及表头。

    `files` 可为 Streamlit UploadedFile，也可为带 name 属性的文件对象。
    空工作表仍会返回，便于界面明确提示用户。
    """
    results: list[SheetData] = []
    for uploaded in files:
        file_name = str(getattr(uploaded, "name", "未命名文件"))
        try:
            if hasattr(uploaded, "seek"):
                uploaded.seek(0)
            sheets = _read_excel(uploaded, file_name)
        except Exception as exc:
            raise RuntimeError(f"文件“{file_name}”读取失败：{exc}") from exc
        for sheet_name, frame in sheets.items():
            headers = [str(column) for column in frame.columns]
            results.append(SheetData(file_name, str(sheet_name), frame, headers, recognize_fields(headers)))
    return results
