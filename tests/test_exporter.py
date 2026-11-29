from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parents[1]))
from core.reader import read_uploaded_files
from core.fields import build_mapping
from core.cleaning import normalize_sheets
from core.deduplication import apply_deduplication, kept_rows
from core.exporter import build_statistics, export_xlsx

def test_export_has_content():
    paths = [Path(__file__).parent / 'fixtures' / 'orders_cleaning_cases.xlsx']
    sheets = read_uploaded_files(paths)
    mappings = {(s.file_name, s.sheet_name): build_mapping(s) for s in sheets}
    data = kept_rows(apply_deduplication(normalize_sheets(sheets, mappings)))
    stats = build_statistics(data)
    blob = export_xlsx(data)
    assert len(blob) > 1000
    assert "总订单数" in stats["统计项"].tolist()

def test_zip_accepts_actual_mapping_keys():
    import io, json, zipfile
    from core.exporter import export_result_zip
    sheets = read_uploaded_files([Path(__file__).parent / 'fixtures' / 'orders_cleaning_cases.xlsx'])
    mappings = {(s.file_name, s.sheet_name): build_mapping(s) for s in sheets}
    data = apply_deduplication(normalize_sheets(sheets, mappings))
    with zipfile.ZipFile(io.BytesIO(export_result_zip(data, mappings))) as archive:
        assert set(archive.namelist()) == {'汇总表.xlsx', '异常行.xlsx', '字段映射.json', '处理日志.txt'}
        assert json.loads(archive.read('字段映射.json'))[0]['字段映射']
