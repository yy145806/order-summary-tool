from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parents[1]))
from core.reader import read_uploaded_files
from core.fields import build_mapping
from core.cleaning import normalize_sheets
from core.deduplication import apply_deduplication, kept_rows

def test_default_retains_split_rows():
    paths = [Path(__file__).parent / 'fixtures' / 'orders_split_rows.xlsx']
    sheets = read_uploaded_files(paths)
    mappings = {(s.file_name, s.sheet_name): build_mapping(s) for s in sheets}
    data = normalize_sheets(sheets, mappings)
    result = apply_deduplication(data)
    assert len(kept_rows(result)) == 13
    assert result['疑似重复'].sum() == 0  # 同订单不同商品不应误判

def test_can_remove_duplicate_key_rows():
    import pandas as pd
    data = pd.DataFrame({'订单号':['1','1'], '商品名称':[' A ','A'], '平台':['P','P'], '退款/状态':['','']})
    result = apply_deduplication(data, retain_split_rows=False)
    assert len(kept_rows(result)) == 1

def test_strategy_a_keeps_same_order_product_rows():
    import pandas as pd
    data = pd.DataFrame({'订单号':['1','1'], '商品名称':['A','A'], '平台':['P','P'], '退款/状态':['',''], '来源行号':[2,3]})
    result = apply_deduplication(data, strategy='A')
    assert len(kept_rows(result)) == 2
    assert result['疑似重复'].all()

def test_strategy_b_removes_later_same_order_product_row():
    import pandas as pd
    data = pd.DataFrame({'订单号':['1','1'], '商品名称':['A','A'], '平台':['P','P'], '退款/状态':['',''], '来源行号':[2,3]})
    result = apply_deduplication(data, strategy='B')
    assert len(kept_rows(result)) == 1
    assert (result['处理原因'] == '疑似重复被剔除').sum() == 1

def test_strategy_b_merges_duplicate_amounts_into_kept_row():
    import pandas as pd
    from decimal import Decimal
    data = pd.DataFrame({'订单号':['1','1'], '商品名称':['A','A'], '平台':['P','P'], '退款/状态':['',''], '来源行号':[2,3], '金额':[Decimal('10.00'), Decimal('10.00')]})
    result = apply_deduplication(data, strategy='B')
    kept = kept_rows(result)
    assert len(kept) == 1
    assert kept.iloc[0]['金额'] == Decimal('20.00')
