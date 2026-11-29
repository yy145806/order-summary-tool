"""Streamlit 一页式订单汇总工具：上传、确认、去重、预览与导出。"""
from __future__ import annotations

import streamlit as st

from core.fields import OPTIONAL_FIELDS, REQUIRED_FIELDS, build_mapping, validate_field_mapping
from core.reader import read_uploaded_files
from core.cleaning import normalize_sheets
from core.deduplication import apply_deduplication, kept_rows
from core.exporter import build_statistics, export_result_zip, export_xlsx

st.set_page_config(page_title="订单汇总工具", page_icon="📦", layout="wide")
st.title("Excel 订单汇总工具")
st.caption("上传 → 字段确认 → 去重选项 → 预览与导出。文件上传至当前服务的会话内存中处理。")
st.info("统计口径说明：有效金额 = 订单实付金额 - 退款金额；标记为‘异常’的行不参与销售额汇总，请下载明细表自行核对；退款行默认不计入有效销售额。")

uploads = st.file_uploader("① 上传订单文件（可多选）", type=["xlsx", "xls", "csv"], accept_multiple_files=True)
if uploads:
    if sum(getattr(upload, "size", 0) for upload in uploads) > 20 * 1024 * 1024:
        st.error("文件总大小超过 20MB，请拆分文件或本地运行。")
        st.stop()
    try:
        sheets = read_uploaded_files(uploads)
    except RuntimeError as exc:
        st.error(str(exc))
        st.stop()
    st.subheader("② 自动识别字段")
    confirmed = True
    mappings = {}
    for index, sheet in enumerate(sheets):
        st.markdown(f"**{sheet.file_name} / {sheet.sheet_name}**（{len(sheet.frame)} 行）")
        st.dataframe(sheet.frame.head(3).fillna(""), use_container_width=True, hide_index=True)
        options = ["（未指定）"] + sheet.headers
        defaults = build_mapping(sheet)
        mapping = {}
        auto_missing = [field for field in REQUIRED_FIELDS if not defaults.get(field)]
        if auto_missing:
            st.warning(f"自动识别未找全字段，请手动指定以下列对应的表头：{', '.join(auto_missing)}")
        else:
            matched = "、".join(f"{field}→{defaults[field]}" for field in (*REQUIRED_FIELDS, *OPTIONAL_FIELDS) if defaults.get(field))
            st.success(f"已自动识别：{matched}")
        with st.expander("字段设置（仅在需要修正时展开）", expanded=bool(auto_missing)):
            cols = st.columns(3)
            for pos, field in enumerate((*REQUIRED_FIELDS, *OPTIONAL_FIELDS)):
                default = defaults.get(field)
                default_index = options.index(default) if default in options else 0
                with cols[pos % 3]:
                    selected = st.selectbox(field, options, index=default_index, key=f"field_{index}_{field}")
                mapping[field] = None if selected == "（未指定）" else selected
        for field in (*REQUIRED_FIELDS, *OPTIONAL_FIELDS):
            mapping.setdefault(field, defaults.get(field))
        result = validate_field_mapping(mapping, sheet.headers)
        mapping_signature = (sheet.frame.to_csv(index=False), tuple(mapping.items()))
        confirmation_key = f"confirmed_mapping_{index}"
        if auto_missing:
            if st.button("确认映射并继续处理", key=f"confirm_mapping_{index}") and result.valid:
                st.session_state[confirmation_key] = mapping_signature
            if st.session_state.get(confirmation_key) != mapping_signature:
                confirmed = False
        if not result.valid:
            confirmed = False
            for error in result.errors:
                st.warning(error)
        mappings[(sheet.file_name, sheet.sheet_name)] = mapping
    if confirmed:
        st.success("所有工作表的必填字段已确认，可以进入下一阶段。")
        st.session_state["field_mappings"] = mappings
        st.subheader("③ 去重选项")
        normalized = normalize_sheets(sheets, mappings)
        if len(normalized) > 50000:
            st.error("数据行数超过 5 万行，请拆分文件或本地运行。")
            st.stop()
        st.write(f"已合并 {len(normalized)} 行，来源信息已保留。")
        retain_split = st.checkbox("保留拆单/同键多行", value=True)
        retain_refunds = st.checkbox("保留退款行", value=True)
        dedup_strategy = st.radio("疑似重复处理策略", ["A：保留所有疑似重复行", "B：剔除完全相同的疑似重复行"], index=0)
        processed = apply_deduplication(normalized, retain_refunds=retain_refunds, retain_split_rows=retain_split, strategy="B" if dedup_strategy.startswith("B") else "A")
        duplicate_count = int(processed["疑似重复"].sum())
        st.info(f"疑似重复组涉及 {duplicate_count} 行；默认只标记，不自动删除。")
        preview = processed[processed["处理结果"].isin(["删除", "剔除"])]
        if len(preview):
            st.warning(f"当前规则将剔除 {len(preview)} 行，请核对预览后确认。")
            st.dataframe(preview, use_container_width=True, hide_index=True)
        import hashlib
        result_signature = hashlib.sha256(processed.to_csv(index=False).encode()).hexdigest()
        if len(preview) and st.button("确认应用删除规则"):
            st.session_state["confirmed_result"] = result_signature
        current = processed if not len(preview) or st.session_state.get("confirmed_result") == result_signature else None
        if current is not None:
            st.subheader("④ 预览与导出")
            st.dataframe(build_statistics(current), use_container_width=True, hide_index=True)
            st.download_button("下载汇总 Excel", data=export_xlsx(current, {"保留拆单/同键多行": retain_split, "保留退款行": retain_refunds}), file_name="订单汇总.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            st.download_button("下载全套结果 ZIP", data=export_result_zip(processed, mappings), file_name="订单汇总结果.zip", mime="application/zip")
else:
    st.info("请先上传一个或多个订单文件。")
