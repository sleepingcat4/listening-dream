"""Build immutable SQLite FTS5 + MARISA indexes from pinned HF metadata and receipts only."""
import argparse,collections,gzip,hashlib,json,math,re,sqlite3,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import marisa_trie
from huggingface_hub import hf_hub_download,snapshot_download,HfApi
from app.common import REPO,tokenize,valid_media_path

def unwrap(value):
 if isinstance(value,dict):
  if value.get('status') not in (None,'completed','succeeded'):return None
  if 'value' in value:return unwrap(value['value'])
  return value.get('text')
 return value
def text(value,limit):
 value=unwrap(value)
 return value[:limit] if isinstance(value,str) else ''
def normalize(row,path):
 if not valid_media_path(path):raise ValueError('Invalid audio path')
 meta=row.get('metadata') if isinstance(row.get('metadata'),dict) else {}
 operation=meta.get('operation') if isinstance(meta.get('operation'),dict) else {}
 title=text(row.get('title'),300) or text(meta.get('title'),300) or 'Untitled dream'
 prompt=text(row.get('sound_prompt'),4000) or text(operation.get('sound_prompt'),4000)
 lyrics=text(row.get('lyrics'),30000) or text(meta.get('lyrics'),30000)
 try:duration=float(unwrap(row.get('duration')) or unwrap(meta.get('duration')))
 except (TypeError,ValueError):duration=None
 if duration is not None and (not math.isfinite(duration) or not 0<duration<=86400):duration=None
 def integer(v):
  try:return max(0,int(v or 0))
  except (TypeError,ValueError):return 0
 vocals=meta.get('has_vocals',row.get('has_vocals'));vocals=int(vocals) if isinstance(vocals,bool) else None
 return {'opaque':hashlib.sha256(('lyria:'+path).encode()).hexdigest()[:24],'path':path,'title':title,'prompt':prompt,'lyrics':lyrics,'duration':duration,'published':text(row.get('created_at') or meta.get('created_at'),40),'favorites':integer(row.get('favorite_count',meta.get('favorite_count'))),'plays':integer(row.get('play_count',meta.get('play_count'))),'vocals':vocals}

def create(db):
 db.executescript('''PRAGMA journal_mode=WAL;
 CREATE TABLE media(id INTEGER PRIMARY KEY,opaque TEXT UNIQUE NOT NULL,path TEXT UNIQUE NOT NULL,title TEXT,prompt TEXT,duration REAL,published TEXT,favorites INTEGER,plays INTEGER,vocals INTEGER,has_lyrics INTEGER,source TEXT NOT NULL DEFAULT 'lyria',revision TEXT);
 CREATE VIRTUAL TABLE search USING fts5(title,prompt,lyrics,tokenize='unicode61 remove_diacritics 2',prefix='2 3 4');
 CREATE INDEX media_published ON media(published DESC,opaque);
 CREATE INDEX media_favorites ON media(favorites DESC,opaque);
 CREATE INDEX media_duration ON media(duration);
 CREATE INDEX media_source ON media(source);
 CREATE INDEX media_vocals ON media(vocals);
 ''')
def add(db,row,path):
 r=normalize(row,path)
 cur=db.execute('insert into media(opaque,path,title,prompt,duration,published,favorites,plays,vocals,has_lyrics) values(?,?,?,?,?,?,?,?,?,?)',tuple(r[k] for k in ('opaque','path','title','prompt','duration','published','favorites','plays','vocals'))+(int(bool(r['lyrics'])),))
 db.execute('insert into search(rowid,title,prompt,lyrics) values(?,?,?,?)',(cur.lastrowid,r['title'],r['prompt'],r['lyrics']))
 return r
def finish(db,out,revision,extra=None):
 db.commit();db.execute("insert into search(search) values('optimize')")
 db.execute("create virtual table vocab using fts5vocab(search,'row')")
 words=[(term,(count,)) for term,count in db.execute('select term,doc from vocab') if len(term)>=2]
 marisa_trie.RecordTrie('<I',words).save(str(out/'terms.marisa'))
 total=db.execute('select count(*) from media').fetchone()[0]
 manifest={'version':1,'repository':REPO,'revision':revision,'total':total,'terms':len(words),'sources':{k:v for k,v in db.execute('select source,count(*) from media group by source')},'built_at':time.time(),'lyrics_available':db.execute('select count(*) from media where has_lyrics=1').fetchone()[0],'duration_available':db.execute('select count(*) from media where duration is not null').fetchone()[0],'vocal_labels':{str(k):v for k,v in db.execute('select vocals,count(*) from media group by vocals')},**(extra or {})}
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2));db.commit();db.execute('pragma wal_checkpoint(truncate)');db.close();return manifest
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--snapshot',type=Path);p.add_argument('--revision');a=p.parse_args()
 out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
 if (out/'catalog.sqlite3').exists():raise RuntimeError('Existing indexes are retained; use a new directory')
 revision=a.revision or HfApi().dataset_info(REPO).sha
 if not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('Pin a commit revision')
 snapshot=a.snapshot or Path(snapshot_download(REPO,repo_type='dataset',revision=revision,allow_patterns=['metadata/*','receipts/**'],max_workers=4))
 release=json.loads((snapshot/'metadata/release.json').read_text())
 for name in ('songs.jsonl.gz','audio-manifest.jsonl.gz'):
  if sha(snapshot/'metadata'/name)!=release['files'][name]['sha256']:raise RuntimeError('Metadata checksum mismatch')
 assigned={}
 with gzip.open(snapshot/'metadata/audio-manifest.jsonl.gz','rt') as f:
  for line in f:
   row=json.loads(line);assigned[row['id']]=row['path']
 uploaded={};receipt_files=sorted((snapshot/'receipts').rglob('*.json'))
 if not receipt_files:raise RuntimeError('Missing upload receipts')
 for file in receipt_files:
  for row in json.loads(file.read_text()):
   if assigned.get(row['id'])!=row['path'] or not valid_media_path(row['path']):raise RuntimeError('Receipt path does not match assignment')
   if not row.get('sha256') or not row.get('size'):raise RuntimeError('Incomplete upload receipt')
   uploaded[row['id']]=row['path']
 db=sqlite3.connect(out/'catalog.sqlite3');create(db);seen=set();count=0
 with gzip.open(snapshot/'metadata/songs.jsonl.gz','rt') as f:
  for line in f:
   row=json.loads(line);ident=row.get('clip_id') or row.get('id')
   if ident in uploaded:
    if ident in seen:raise RuntimeError('Duplicate source identifier')
    add(db,row,uploaded[ident]);seen.add(ident);count+=1
    if count%5000==0:db.commit();print('indexed',count,flush=True)
 if len(seen)!=len(uploaded):raise RuntimeError('Receipt/source metadata join is incomplete')
 if count!=280179:raise RuntimeError(f'Unexpected release membership {count}; review before publishing')
 print(json.dumps(finish(db,out,revision,{'receipt_files':len(receipt_files),'excluded_source_records':len(assigned)-count,'membership':'uploaded checksum receipts'})),flush=True)
if __name__=='__main__':main()
