"""订单疑似重复识别及可配置过滤。"""
from __future__ import annotations

import re
import pandas as pd


def normalize_product_name(value: object) -> str:
    """生成保守的商品匹配键：去首尾空白并折叠连续空白。"""
    if value is None or pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value).strip())


def _is_refund(value: object) -> bool:
    return any(word in str(value or "") for word in ("退款", "退货", "已退款"))


def apply_deduplication(
    data: pd.DataFrame,
    *,
    retain_refunds: bool = True,
    retain_split_rows: bool = True,
    strategy: str | None = None,
) -> pd.DataFrame:
    """标记并按选项过滤疑似重复行，默认保留退款和拆单行。"""
    result = data.copy()
    result["商品匹配键"] = result["商品名称"].map(normalize_product_name)
    platform = result.get("平台", pd.Series("", index=result.index)).fillna("").astype(str)
    result["退款行"] = result.get("退款/状态", pd.Series("", index=result.index)).map(_is_refund)
    # 退款与销售分开比较，避免同一订单的退款行覆盖正常销售行。
    result["比较组"] = result["退款行"].map({True: "退款", False: "销售"})
    source_row = result["来源行号"] if "来源行号" in result else pd.Series(result.index + 2, index=result.index)
    result["唯一键"] = platform + "|" + result["订单号"].fillna("").astype(str) + "|" + result["商品匹配键"] + "|" + result["比较组"] + "|" + source_row.astype(str)
    result["去重键"] = platform + "|" + result["订单号"].fillna("").astype(str) + "|" + result["商品匹配键"] + "|" + result["比较组"]
    result["疑似重复"] = result["去重键"].duplicated(keep=False) & result["订单号"].notna() & result["订单号"].ne("") & result["商品匹配键"].ne("")
    result["处理结果"] = "保留"
    result["处理原因"] = ""
    if "无效订单" in result:
        invalid = result["无效订单"]
        result.loc[invalid, "处理结果"] = "剔除"
        result.loc[invalid, "处理原因"] = result.loc[invalid, "无效订单原因"]
    if not retain_refunds:
        mask = result["退款行"]
        result.loc[mask, "处理结果"] = "剔除"
        result.loc[mask, "处理原因"] = "用户选择剔除退款行"
    remove_duplicates = strategy == "B" or (strategy is None and not retain_split_rows)
    if remove_duplicates:
        candidate = result["疑似重复"] & (result["处理结果"] != "剔除")
        # 保留每组第一行，删除其余同键行；退款行按上面的独立选项处理。
        duplicate_after_first = candidate & result.duplicated("去重键", keep="first")
        if "金额" in result:
            for key, group in result.loc[candidate].groupby("去重键", sort=False):
                first_index = group.index[0]
                amounts = [value for value in group["金额"] if value is not None and not pd.isna(value)]
                if len(amounts) > 1:
                    result.loc[first_index, "金额"] = sum(amounts, start=amounts[0] - amounts[0])
        result.loc[duplicate_after_first, "处理结果"] = "剔除"
        result.loc[duplicate_after_first, "处理原因"] = "疑似重复被剔除"
    return result


def kept_rows(data: pd.DataFrame) -> pd.DataFrame:
    """返回处理结果为“保留”的行。"""
    return data.loc[data["处理结果"].eq("保留")].copy()
