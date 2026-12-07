"""Bounded parsers; every returned passage has a locator and document hash."""
import csv, hashlib, io, json, re, sqlite3
from pathlib import Path
from datetime import datetime, timezone, date
from defusedxml import ElementTree
from pypdf import PdfReader
from .contracts import InputError, AccessError

def stamp(): return datetime.now(timezone.utc).isoformat()

def source_block_reason(db, sid, scope='invoice:local'):
    """Same eligibility rule as retrieval: active, in scope, and already effective."""
    row=db.execute('SELECT status,scope,effective FROM sources WHERE id=?',(sid,)).fetchone()
    if not row or row[0]!='active': return 'source_not_active'
    if row[1]!=scope: return 'source_not_authorized'
    if row[2]:
        try: effective=date.fromisoformat(row[2])
        except ValueError: return 'source_not_effective'
        if effective>datetime.now(timezone.utc).date(): return 'source_not_effective'
    return None
def digest(b): return hashlib.sha256(b).hexdigest()
def unique_json(pairs):
    result = {}
    for k,v in pairs:
        if k in result: raise InputError('duplicate JSON key')
        result[k]=v
    return result

def flatten_json(value, path='$'):
    if isinstance(value, dict):
        for k,v in value.items(): yield from flatten_json(v, f'{path}.{k}')
    elif isinstance(value,list):
        for i,v in enumerate(value): yield from flatten_json(v,f'{path}[{i}]')
    else: yield path, f'{path}: {json.dumps(value,ensure_ascii=False)}'

_PACKED_LABEL=re.compile(r'\s{2,}(?=[A-Za-z][A-Za-z #]{0,30}:\s*\S)')
def split_packed_labels(text):
    """Separate two labeled fields that a renderer placed on one physical line."""
    pieces=[]; rest=text.strip()
    while rest:
        match=_PACKED_LABEL.search(rest)
        if not match or ':' not in rest[:match.start()]:
            pieces.append(rest); break
        pieces.append(rest[:match.start()].strip())
        rest=rest[match.start():].strip()
    return [piece for piece in pieces if piece]
def _labeled_passages(prefix, lines):
    passages=[]
    for i,line in enumerate(lines,1):
        pieces=split_packed_labels(line)
        if len(pieces)==1: passages.append((f'{prefix}{i}', pieces[0]))
        else:
            for part,piece in enumerate(pieces,1): passages.append((f'{prefix}{i}/part:{part}', piece))
    return passages
def parse_txt(raw):
    return _labeled_passages('line:', [line for line in raw.decode('utf-8-sig').splitlines() if line.strip()])
def parse_json(raw): return list(flatten_json(json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique_json,parse_float=str)))
_SUMMARY_LABEL=re.compile(r'^(?:subtotal|grand\s*total|total|tax(?:\s*\([^)]*\))?|sales\s*tax|shipping|amount\s*due)\s*:?\s*$',re.I)
_SUMMARY_NUMBER=re.compile(r'\$?\s*(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$')
def _label_column(rows):
    """A two-column sheet whose first cells are field names, not a headered item table."""
    if len(rows[0])!=2: return False
    from .extraction import ALIASES, keynorm
    known=set().union(*ALIASES.values())
    known.update({'date','unitprice','linetotal','tax','subtotal','note','notes','currency','paymentterms','taxamount','taxrate','price','rate'})
    seen=[keynorm(row[0]) for row in rows[1:] if row and row[0].strip()]
    hits=sum(key in known for key in seen)
    return len(seen)>=3 and hits*2>=len(seen)
def parse_csv(raw):
    rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig')),strict=True))
    if len(rows)<2 or len(set(rows[0]))!=len(rows[0]) or any(len(r)!=len(rows[0]) for r in rows[1:]): raise InputError('CSV header or row mismatch')
    if _label_column(rows):
        return [(f'row:{i}/col:2',f'{row[0].strip()}: {row[1].strip()}') for i,row in enumerate(rows[1:],2) if row[0].strip() and row[1].strip() not in ('','null','None')]
    passages=[]
    for i,row in enumerate(rows[1:],2):
        filled=[(j,value.strip()) for j,value in enumerate(row,1) if value.strip()]
        if len(filled)==2 and _SUMMARY_LABEL.match(filled[0][1]) and _SUMMARY_NUMBER.fullmatch(filled[1][1]):
            passages.append((f'row:{i}/col:{filled[1][0]}',f'{filled[0][1].rstrip(":").strip()}: {filled[1][1]}'))
            continue
        passages.extend((f'row:{i}/col:{j}',f'{header}: {value}') for j,(header,value) in enumerate(zip(rows[0],row),1))
    return passages
def parse_xml(raw):
    root=ElementTree.fromstring(raw)
    def walk(el,path):
        for k,v in el.attrib.items(): yield f'{path}/@{k}',f'{k}: {v}'
        if el.text and el.text.strip(): yield path,f'{el.tag.split("}")[-1]}: {el.text.strip()}'
        for i,ch in enumerate(el,1): yield from walk(ch,f'{path}/{ch.tag.split("}")[-1]}[{i}]')
    return list(walk(root,'/'+root.tag.split('}')[-1]))
def parse_pdf(raw):
    reader=PdfReader(io.BytesIO(raw))
    if reader.is_encrypted: raise InputError('encrypted PDF; provide unlocked copy')
    if len(reader.pages)>50: raise InputError('PDF exceeds page limit')
    result=[]
    for p,page in enumerate(reader.pages,1):
        txt=page.extract_text() or ''
        if not txt.strip(): raise InputError('PDF page has no text; provide OCR text or searchable PDF')
        result.extend(_labeled_passages(f'page:{p}/line:', [line for line in txt.splitlines() if line.strip()]))
    return result
PARSERS={'.txt':parse_txt,'.json':parse_json,'.csv':parse_csv,'.xml':parse_xml,'.pdf':parse_pdf}

class EvidenceStore:
    def __init__(self,db,root,runtime,cfg):
        self.db=db; self.root=Path(root).resolve(); self.runtime=Path(runtime); self.cfg=cfg
        self.db.execute('CREATE TABLE IF NOT EXISTS sources (id TEXT PRIMARY KEY, name TEXT, scope TEXT, status TEXT, refreshed TEXT, effective TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS passages (source TEXT, anchor TEXT, text TEXT, PRIMARY KEY(source,anchor))')
        self.db.commit()
    def ingest(self,path, supersedes=None, effective=None):
        if effective is not None:
            try: valid_date=date.fromisoformat(effective)
            except ValueError: raise InputError('invalid effective date') from None
            if valid_date>datetime.now(timezone.utc).date(): raise InputError('future-effective replacement is not active yet')
        path=Path(path).resolve()
        if not path.is_relative_to(self.root): raise AccessError('file outside approved invoice root')
        if not path.is_file(): raise InputError('file missing')
        if path.suffix.lower() not in PARSERS: raise InputError('unsupported file format')
        if path.stat().st_size>self.cfg.max_file_bytes: raise InputError('file exceeds size limit')
        with path.open('rb') as f: raw=f.read(self.cfg.max_file_bytes+1)
        if len(raw)>self.cfg.max_file_bytes: raise InputError('file exceeds size limit')
        sid=digest(raw)
        old=self.db.execute('SELECT status FROM sources WHERE id=?',(sid,)).fetchone()
        if old and old[0]!='active': raise AccessError('source revoked or superseded')
        try: passages=PARSERS[path.suffix.lower()](raw)
        except InputError: raise
        except Exception as e: raise InputError(f'parse failure ({type(e).__name__})') from None
        if not passages or sum(len(a)+len(t) for a,t in passages)>self.cfg.max_evidence_chars: raise InputError('empty or oversized extracted evidence; split or replace file')
        if supersedes is not None:
            if supersedes==sid: raise InputError('replacement is identical to current source')
            previous=self.get(supersedes)
            # Explicit operator action; independently verify both source invoice identities.
            from .extraction import offline_extract
            a=offline_extract(previous).invoice_id; b=offline_extract(dict(passages)).invoice_id
            if not a or not b or a.value.casefold()!=b.value.casefold(): raise InputError('replacement invoice identity differs or is missing')
        originals=self.runtime/'originals'; originals.mkdir(exist_ok=True)
        target=originals/(sid+path.suffix.lower())
        if not target.exists(): target.write_bytes(raw)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO sources VALUES (?,?,?,?,?,?)',(sid,path.name,'invoice:local','active',stamp(),effective))
            self.db.executemany('INSERT OR IGNORE INTO passages VALUES (?,?,?)',[(sid,a,t) for a,t in passages])
            if self.db.execute('SELECT count(*) FROM passages WHERE source=?',(sid,)).fetchone()[0]!=len(passages): raise InputError('index integrity failure')
            if supersedes is not None:
                changed=self.db.execute("UPDATE sources SET status='superseded' WHERE id=? AND status='active' AND scope='invoice:local'",(supersedes,)).rowcount
                if changed!=1: raise AccessError('previous source is no longer active')
                self.db.execute('UPDATE sources SET refreshed=?,effective=? WHERE id=?',(stamp(),effective,sid))
        return sid
    def describe(self,sid):
        row=self.db.execute('SELECT name,scope,status,refreshed,effective FROM sources WHERE id=?',(sid,)).fetchone()
        if not row: raise AccessError('source unavailable or outside scope')
        name,scope,status,refreshed,effective=row
        return {'id':sid,'name':name,'scope':scope,'status':status,'refreshed':refreshed,'effective':effective,'version':sid,'content_hash':sid,'source_type':Path(name).suffix.lower()}
    def get(self,sid,scope='invoice:local'):
        reason=source_block_reason(self.db,sid,scope)
        if reason in ('source_not_active','source_not_authorized'): raise AccessError('source unavailable or outside scope')
        if reason: raise AccessError('source not effective yet')
        return dict(self.db.execute('SELECT anchor,text FROM passages WHERE source=? ORDER BY rowid',(sid,)))
    def revoke(self,sid):
        self.get(sid)
        with self.db: self.db.execute("UPDATE sources SET status='revoked' WHERE id=? AND scope='invoice:local'",(sid,))
