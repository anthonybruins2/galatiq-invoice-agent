"""General extraction cases. Expected outcomes were chosen from the document text and the stock policy before the run.

WidgetA stock 15, WidgetB 10, GadgetX 5, FakeItem 0. A total above $10,000 holds only when no inventory rule rejects.
A relative due date stays unresolved. An explicit non-USD currency stays unpaid. A negative total is not payable.
"""
import json, sqlite3
from pathlib import Path
from acme.contracts import Config
from acme.workflow import Workflow

def env(tmp_path):
    root=tmp_path/'invoices'; root.mkdir()
    return root, Config(invoice_root=str(root), runtime_dir=str(tmp_path/'runtime'))

def payments(cfg):
    database=Path(cfg.runtime_dir)/'inventory.db'
    if not database.exists(): return []
    with sqlite3.connect(database) as db:
        return db.execute('SELECT invoice_id, amount FROM payments ORDER BY created').fetchall()

def run(cfg, path):
    return Workflow(cfg).run(path)

def test_nested_line_carries_price_amount_and_note(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'nested.json'
    path.write_text(json.dumps({
        'invoice_number':'SYN-NEST-1','vendor':{'name':'Northwind Supply','address':'1 Dock Street'},
        'due_date':'2027-03-01','currency':'USD',
        'line_items':[
            {'item':'WidgetA','quantity':2,'unit_price':'40.00','amount':'80.00','note':'boxed'},
            {'item':'WidgetB','quantity':1,'unit_price':'20.00','amount':'20.00','note':'spare'},
        ],
        'subtotal':'100.00','tax_amount':'0.00','total':'100.00'}), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='paid_mock', result
    assert result['invoice']['items']==[('WidgetA',2),('WidgetB',1)]
    assert payments(cfg)==[('syn-nest-1','100.00')]

def test_wide_table_uses_the_footer_total(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'table.csv'
    path.write_text('\n'.join([
        'Invoice Number,Vendor,Date,Due Date,Item,Qty,Unit Price,Line Total',
        'SYN-TABLE-1,Harbor Goods,03/02/2027,04/02/2027,WidgetA,2,40.00,80.00',
        'SYN-TABLE-1,Harbor Goods,03/02/2027,04/02/2027,WidgetB,1,20.00,20.00',
        ',,,,,,Subtotal:,100.00',
        ',,,,,,Tax (5%):,5.00',
        ',,,,,,Total:,105.00','']), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='paid_mock', result
    assert result['invoice']['amount']=='105.00'
    assert result['invoice']['items']==[('WidgetA',2),('WidgetB',1)]

def test_vertical_labels_and_repeated_items_aggregate_under_stock(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'vertical.csv'
    path.write_text('\n'.join([
        'field,value','invoice_number,SYN-VERT-1','vendor,Plain Labels Co','date,2027-03-04','due_date,2027-04-04',
        'item,WidgetA','quantity,4','unit_price,10.00','item,WidgetA','quantity,3','unit_price,10.00','total,70.00','']), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='paid_mock', result
    assert result['invoice']['items']==[('WidgetA',3),('WidgetA',4)]
    assert payments(cfg)==[('syn-vert-1','70.00')]

def test_abbreviated_labels_and_a_priced_quantity_line(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'short.txt'
    path.write_text('\n'.join([
        'Vndr: Short Name Supply','Inv #: SYN-ABBR-1','Dt: Mar 01 2027','Due Dt: 2027-04-01','',
        'GadgetX qty 2 @ $15 ea','','Amt: $30.00','']), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='paid_mock', result
    assert result['invoice']['invoice_id']=='SYN-ABBR-1'
    assert result['invoice']['items']==[('GadgetX',2)]

def test_spaced_product_names_and_day_month_due_date(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'spaced.txt'
    path.write_text('\n'.join([
        'FROM: Spaced Goods','INV NO: SYN-SPACE-1','DATE: 02-Mar-2027','DUE: 02-Apr-2027','',
        'ITEM     QTY    PRICE    TOTAL',
        'Widget A   2    $10     $20.00',
        'Gadget X   1    $15     $15.00',
        'TOTAL: $35.00','']), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='paid_mock', result
    assert result['invoice']['due_date']=='2027-04-02'
    assert result['invoice']['items']==[('GadgetX',1),('WidgetA',2)]

def test_bare_invoice_number_and_order_qualifier(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'bare.txt'
    path.write_text('\n'.join([
        'INVOICE #SYN-BARE-1','Vendor: Qualifier Supply','Due Date: 2027-05-01','',
        'WidgetA (rush order)        2      $10.00     $20.00','TOTAL: $20.00','']), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='paid_mock', result
    assert result['invoice']['invoice_id']=='SYN-BARE-1'
    assert result['invoice']['items']==[('WidgetA',2)]

def test_email_sender_is_not_the_vendor_and_unknown_items_reject(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'mail.txt'
    path.write_text('\n'.join([
        'From: billing@example.test','Vendor: Unknown Goods','Invoice: SYN-UNK-1','Due: 2027-05-02','',
        '- SuperWidget       x4     $10.00 each','Total: $40.00','']), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='rejected', result
    assert 'unknown_item' in result['reason_codes']
    assert result['invoice']['vendor']=='Unknown Goods'
    assert payments(cfg)==[]

def test_relative_due_date_stays_unresolved(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'relative.txt'
    path.write_text('Invoice Number: SYN-REL-1\nVendor: Relative Date Co\nDue Date: yesterday\nFakeItem qty: 2 unit price: $5.00\nTotal: $10.00\n', encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='held', result
    assert payments(cfg)==[]

def test_negative_total_and_blank_vendor_are_not_payable(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'negative.json'
    path.write_text(json.dumps({'invoice_number':'SYN-NEG-1','vendor':{'name':''},'due_date':None,
        'line_items':[{'item':'WidgetA','quantity':-2,'unit_price':'10.00'}],'tax_amount':'0.00','total':'-20.00','currency':'USD'}), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='held', result
    assert payments(cfg)==[]

def test_explicit_foreign_currency_stays_unpaid(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'foreign.xml'
    path.write_text('<invoice><invoice_number>SYN-EUR-1</invoice_number><vendor>Euro Supply</vendor><due_date>2027-06-01</due_date><currency>EUR</currency><items><line><item>WidgetA</item><quantity>1</quantity></line></items><total>10.00</total></invoice>', encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='held', result
    assert 'unsupported_currency' in result['reason_codes']
    assert payments(cfg)==[]

def test_two_quantities_on_one_line_stay_unresolved(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'ambiguous.txt'
    path.write_text('Invoice Number: SYN-AMB-1\nVendor: Ambiguous Supply\nDue Date: 2027-06-02\nWidgetA qty: 2 or 3\nTotal: $20.00\n', encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='held', result
    assert payments(cfg)==[]

def test_missing_due_date_stays_unpaid(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'nodue.txt'
    path.write_text('Invoice Number: SYN-NODUE-1\nVendor: Missing Date Co\nWidgetA x 1\nTotal: $10.00\n', encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='held', result
    assert payments(cfg)==[]

def test_quantity_above_stock_rejects(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'over.txt'
    path.write_text('Invoice Number: SYN-OVER-1\nVendor: Over Stock Co\nDue Date: 2027-07-01\nWidgetA qty: 16 unit price: $1.00\nTotal: $16.00\n', encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='rejected', result
    assert 'stock_mismatch' in result['reason_codes']
    assert payments(cfg)==[]

def test_repeated_lines_aggregate_above_stock(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'repeat.json'
    path.write_text(json.dumps({'invoice_number':'SYN-REP-1','vendor':{'name':'Repeat Supply'},'due_date':'2027-07-02','total':'18.00',
        'line_items':[{'item':'WidgetA','quantity':9,'amount':'9.00'},{'item':'WidgetA','quantity':9,'amount':'9.00'}]}), encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='rejected', result
    assert result['invoice']['items']==[('WidgetA',9),('WidgetA',9)]
    assert 'stock_mismatch' in result['reason_codes']
    assert payments(cfg)==[]

def test_equivalent_document_does_not_pay_twice_and_a_change_stays_held(tmp_path):
    root,cfg=env(tmp_path)
    text=root/'first.txt'
    text.write_text('Invoice Number: SYN-DUP-1\nVendor: Duplicate Supply\nDue Date: 2027-08-01\nWidgetB x 2\nTotal: $20.00\n', encoding='utf-8')
    other=root/'first.json'
    other.write_text(json.dumps({'invoice_number':'SYN-DUP-1','vendor':{'name':'Duplicate Supply'},'due_date':'2027-08-01','total':'20.00','line_items':[{'item':'WidgetB','quantity':2}]}), encoding='utf-8')
    changed=root/'changed.json'
    changed.write_text(json.dumps({'invoice_number':'SYN-DUP-1','vendor':{'name':'Duplicate Supply'},'due_date':'2027-08-01','total':'30.00','line_items':[{'item':'WidgetB','quantity':3}]}), encoding='utf-8')
    workflow=Workflow(cfg)
    first=workflow.run(text)
    second=workflow.run(other)
    third=workflow.run(changed)
    assert first['status']=='paid_mock', first
    assert second['status']=='duplicate', second
    assert third['status']=='held', third
    assert 'revision_conflict' in third['reason_codes']
    assert payments(cfg)==[('syn-dup-1','20.00')]

def test_packed_header_fields_on_one_line(tmp_path):
    root,cfg=env(tmp_path)
    path=root/'packed.txt'
    path.write_text('Invoice: SYN-PACK-1          Date: 2027-04-02\nVendor: Packed Supply          Due: 2027-05-02\nWidgetA      1     $12.00     $12.00\nTotal: $12.00\n', encoding='utf-8')
    result=run(cfg, path)
    assert result['status']=='paid_mock', result
    assert result['invoice']['invoice_id']=='SYN-PACK-1'
    assert result['invoice']['vendor']=='Packed Supply'
    assert result['invoice']['due_date']=='2027-05-02'
    assert result['invoice']['items']==[('WidgetA',1)]
