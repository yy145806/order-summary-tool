import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from core.reader import read_uploaded_files
from core.fields import build_mapping
from core.cleaning import normalize_sheets
from core.deduplication import apply_deduplication
from core.exporter import build_statistics

def test_invalid_status_excluded_from_statistics():
    path = Path(__file__).parent / 'fixtures' / 'orders_refund.xlsx'
    sheets = read_uploaded_files([path])
    mappings = {(s.file_name, s.sheet_name): build_mapping(s) for s in sheets}
    data = normalize_sheets(sheets, mappings)
    data.loc[0, '退款/状态'] = '待付款'
    data.loc[1, '退款/状态'] = '已取消'
    data['无效订单'] = data['退款/状态'].str.contains('已取消|待付款|未付款|交易关闭', regex=True, na=False)
    data['处理结果'] = data['无效订单'].map({True:'剔除',False:'保留'})
    stats = build_statistics(apply_deduplication(data))
    assert stats.loc[stats['统计项'].eq('无效订单数（取消/待付款）'),'数值'].iloc[0] == 2
