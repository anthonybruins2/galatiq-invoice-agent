"""Normalized evidence and bounded retrieval for one authorized invoice."""
from .extraction import parse_label

def passage_group(anchor):
    if anchor.startswith('row:'): return anchor.split('/col:')[0]
    if anchor.startswith('$') and '.' in anchor: return anchor.rsplit('.',1)[0]
    if anchor.startswith('/') and '/' in anchor[1:]: return anchor.rsplit('/',1)[0]
    return None

def prepare(source, passages):
    """Keep labels, locators, and neighboring lines. Do not drop a row's other cells."""
    items=list(passages.items())
    records=[]
    for index,(anchor,text) in enumerate(items):
        label,value=parse_label(text)
        records.append({
            'source_id':source['id'],
            'document_id':source['id'],
            'content_hash':source.get('content_hash',source['id']),
            'version':source.get('version',source['id']),
            'source_type':source.get('source_type'),
            'status':source.get('status'),
            'scope':source.get('scope'),
            'effective':source.get('effective'),
            'anchor':anchor,
            'text':text,
            'label':label,
            'value':value if value else None,
            'group':passage_group(anchor),
            'context_before':items[index-1][1] if index else '',
            'context_after':items[index+1][1] if index+1<len(items) else '',
        })
    return records

def _size(rows):
    return sum(len(row['anchor'])+len(row['text']) for row in rows)

def retrieve(records, budget_chars):
    """Return the whole invoice when it fits. A partial selection is never approval-ready."""
    if _size(records)<=budget_chars:
        return {'records':records,'complete':True,'omitted':0}
    chosen=[]; used=set()
    def add(row):
        if row['anchor'] in used: return True
        if _size(chosen)+len(row['anchor'])+len(row['text'])>budget_chars: return False
        chosen.append(row); used.add(row['anchor']); return True
    for row in records:
        if row.get('label') or ' x ' in row['text'].lower():
            if not add(row): break
    groups={row.get('group') for row in chosen if row.get('group')}
    for row in records:
        if row.get('group') in groups: add(row)
    return {'records':chosen,'complete':False,'omitted':len(records)-len(chosen)}
