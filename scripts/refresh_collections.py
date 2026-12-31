"""Extend the receipt-verified Lyria index with pinned, metadata-only HF snapshots.

Never downloads audio or exposes HF credentials to the web process. Build in a
new directory; callers validate and atomically switch it before restarting readers.
"""
import argparse,datetime,hashlib,json,math,re,shutil,sqlite3,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huggingface_hub import HfApi,snapshot_download
from scripts.build_index import finish
from scripts.mureka_links import attach_links
SOURCES={'mureka':'teamsleeping/Mureka-100K','ai-cover':'teamsleeping/AI-Cover'}
def number(value):
 try:
  value=float(value)
  return value if math.isfinite(value) and value>=0 else None
 except (TypeError,ValueError):return None
def normalized(source,row,revision):
 ident=str(row.get('song_id' if source=='mureka' else 'id',''))
 if not ident or len(ident)>160:raise ValueError('Invalid source ID')
 title=str(row.get('title') or 'Untitled dream')[:300]
 if source=='mureka':
  prompt=' · '.join(str(v) for v in [row.get('model',''),*(row.get('tags') or []),*(row.get('moods') or [])] if v)[:4000]
  path='metadata/'+hashlib.sha256(ident.encode()).hexdigest();lyrics='';vocals=None;published=row.get('published_at') or row.get('generated_at')
  if isinstance(published,(int,float)):published=datetime.datetime.fromtimestamp(published/1000 if published>1e11 else published,datetime.timezone.utc).isoformat()
 else:
  if not re.fullmatch('[a-f0-9-]{36}',ident) or not re.fullmatch('[a-f0-9]{64}',row.get('audio_sha256','')) or row.get('model')!='Lyria 4':raise ValueError('Unverified AI-Cover metadata')
  path='songs/'+ident+'/audio.m4a';prompt=str(row.get('prompt') or '')[:4000];lyrics=str(row.get('generated_lyrics') or '')[:30000];vocals=None;published=row.get('created_at')
 return dict(opaque=hashlib.sha256((source+':'+ident).encode()).hexdigest()[:24],path=path,title=title,prompt=prompt,lyrics=lyrics,duration=number(row.get('duration_seconds')),published=str(published or '')[:40],favorites=int(number(row.get('favorite_count')) or 0),plays=int(number(row.get('play_count')) or 0),vocals=vocals,source=source,revision=revision)
def insert(db,row):
 keys=('opaque','path','title','prompt','duration','published','favorites','plays','vocals','source','revision')
 cur=db.execute('insert into media('+','.join(keys)+',has_lyrics) values('+','.join('?' for _ in range(len(keys)+1))+')',tuple(row[k] for k in keys)+(int(bool(row['lyrics'])),))
 db.execute('insert into search(rowid,title,prompt,lyrics) values(?,?,?,?)',(cur.lastrowid,row['title'],row['prompt'],row['lyrics']))
def rebuild(base,out,snapshots):
 if out.exists():raise ValueError('Use a new output directory')
 out.mkdir(parents=True);shutil.copy2(base/'catalog.sqlite3',out/'catalog.sqlite3');manifest=json.loads((base/'manifest.json').read_text());db=sqlite3.connect(out/'catalog.sqlite3')
 columns={r[1] for r in db.execute('pragma table_info(media)')}
 if 'source' not in columns:db.execute("alter table media add column source TEXT NOT NULL DEFAULT 'lyria'")
 if 'revision' not in columns:db.execute('alter table media add column revision TEXT')
 db.execute('create index if not exists media_source on media(source)')
 db.execute("delete from search where rowid in (select id from media where source!='lyria')");db.execute("delete from media where source!='lyria'")
 revisions={};counts={}
 for source,(revision,rows) in snapshots.items():
  revisions[source]=revision;seen=set()
  for row in rows:
   item=normalized(source,row,revision)
   if item['opaque'] in seen:raise ValueError('Duplicate source identifier')
   seen.add(item['opaque']);insert(db,item)
  if not seen:raise ValueError('Empty source snapshot')
  counts[source]=len(seen)
 db.execute('drop table if exists vocab')
 return finish(db,out,manifest['revision'],{'source_revisions':revisions,'membership':'Lyria upload receipts; Mureka published metadata; AI-Cover uploaded audio metadata'})
def main():
 import pyarrow.parquet as pq
 p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--cache',type=Path,required=True);args=p.parse_args();api=HfApi();snapshots={}
 for source,repo in SOURCES.items():
  revision=api.dataset_info(repo).sha
  if source=='mureka':
   audit_path=snapshot_download(repo,repo_type='dataset',revision=revision,allow_patterns=['audit.json'],cache_dir=args.cache,max_workers=2)
   audit=json.loads((Path(audit_path)/'audit.json').read_text());files=[f['remote'] for f in audit['files']]
   if not files or len(files)>100 or any(not re.fullmatch(r'data/[a-zA-Z0-9_-]+/batch-\d{5}/metadata\.parquet',name) for name in files):raise ValueError('Unexpected Mureka snapshot paths')
   root=Path(snapshot_download(repo,repo_type='dataset',revision=revision,allow_patterns=files+['url-index/mureka-all-urls.csv'],cache_dir=args.cache,max_workers=2))
   links=root/'url-index/mureka-all-urls.csv'
   rows=[r for name in files for r in pq.read_table(root/name).to_pylist()]
   if len(rows)!=audit['selected']:raise ValueError('Mureka audit membership mismatch')
  else:
   root=Path(snapshot_download(repo,repo_type='dataset',revision=revision,allow_patterns=['songs/*/metadata.json'],cache_dir=args.cache,max_workers=3))
   rows=[]
   for file in sorted((root/'songs').glob('*/metadata.json')):
    row=json.loads(file.read_text())
    # Only current, audio-verified generation records; historical pilots have other layouts.
    if row.get('audio_sha256') and row.get('model')=='Lyria 4':rows.append(row)
  snapshots[source]=(revision,rows)
 report=rebuild(args.base,args.output,snapshots)
 report['mureka_links']=attach_links(args.output/'catalog.sqlite3',links)
 print(json.dumps(report),flush=True)
if __name__=='__main__':main()
