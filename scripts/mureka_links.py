"""Join the published URL index to an offline catalog. Never request media."""
import csv, hashlib, re, sqlite3
from collections import Counter
from contextlib import closing

def attach_links(catalog, csv_path):
 counts=Counter()
 with closing(sqlite3.connect(catalog)) as db, db, csv_path.open(encoding='utf-8-sig',newline='') as stream:
  pending={r[0] for r in db.execute("select opaque from media where source='mureka'")}
  if 'mureka_url' not in {r[1] for r in db.execute('pragma table_info(media)')}:
   db.execute('alter table media add column mureka_url TEXT')
  for row in csv.DictReader(stream):
   ident=hashlib.sha256(('mureka:'+row['song_id']).encode()).hexdigest()[:24]
   if ident not in pending:raise ValueError('Duplicate or unknown Mureka ID')
   pending.remove(ident)
   fmt,url=row['format'],row['media_url']
   if fmt=='unresolved' and not url:url=None
   elif fmt not in ('mp3','m4a') or not re.fullmatch(r'https://static-cos\.mureka\.ai/cos-prod/[a-zA-Z0-9_/-]+\.(?:mp3|m4a)',url) or not url.endswith('.'+fmt):
    raise ValueError('Invalid Mureka link')
   db.execute('update media set mureka_url=? where opaque=?',(url,ident))
   counts[fmt]+=1
  if pending:raise ValueError('Incomplete URL index')
 return dict(counts)
