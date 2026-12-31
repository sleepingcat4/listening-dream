"""Literal metadata search: FTS5 BM25 ranking and memory-mapped MARISA completions."""
import itertools,json,sqlite3,threading,unicodedata
from pathlib import Path
import marisa_trie
from .common import tokenize
class SearchIndex:
 def __init__(self,root):
  self.root=Path(root);self.manifest=json.loads((self.root/'manifest.json').read_text());self.trie=marisa_trie.RecordTrie('<I').mmap(str(self.root/'terms.marisa'));self.local=threading.local()
 def db(self):
  if not hasattr(self.local,'db'):
   db=sqlite3.connect('file:'+str(self.root/'catalog.sqlite3')+'?mode=ro&immutable=1',uri=True);db.row_factory=sqlite3.Row;db.execute('pragma cache_size=-4096');self.local.db=db
  return self.local.db
 def media(self,opaque):return self.db().execute('select * from media where opaque=?',(opaque,)).fetchone()
 def stats(self):return {**{k:self.manifest[k] for k in ('total','lyrics_available','duration_available','vocal_labels')},'sources':self.manifest.get('sources',{'lyria':self.manifest['total']})}
 def public(self,row):
  link=row['mureka_url'] if 'mureka_url' in row.keys() and row['source']=='mureka' else None
  return {'external_url':link,**{k:row[k] for k in ('title','prompt','duration','published','favorites','plays','vocals','has_lyrics')},'id':row['opaque'],'source':row['source'] if 'source' in row.keys() else 'lyria','playable':bool(row['path']) and ('source' not in row.keys() or row['source']!='mureka'),'media_url':'/media/'+row['opaque'] if row['path'] and ('source' not in row.keys() or row['source']!='mureka') else None}
 def suggest(self,query):
  words=tokenize(query)
  if not words:return []
  # FTS5 folds accents, so completions use its corresponding folded prefix.
  prefix=''.join(c for c in unicodedata.normalize('NFD',words[-1]) if not unicodedata.combining(c))
  keys=list(itertools.islice(self.trie.iterkeys(prefix),128));keys.sort(key=lambda k:(-self.trie[k][0][0],k))
  return keys[:8]
 def search(self,query='',vocals='all',length='all',sort='relevance',page=0,size=24,source='all'):
  db=self.db();words=list(dict.fromkeys(tokenize(query)))[:8];params=[];conditions=[]
  if source!='all':
   if 'sources' not in self.manifest:
    if source!='lyria':return {'items':[],'total':0,'limited':False,'has_more':False}
   else:conditions.append('m.source=?');params.append(source)
  if vocals in ('yes','no','unknown'):
   conditions.append({'yes':'m.vocals=1','no':'m.vocals=0','unknown':'m.vocals is null'}[vocals])
  if length!='all':
   conditions.append({'short':'m.duration<60','medium':'m.duration>=60 and m.duration<180','long':'m.duration>=180','unknown':'m.duration is null'}[length])
  base='media m';limited=False
  if words:
   base+=' join search on search.rowid=m.id';conditions.insert(0,'search match ?')
   params.insert(0,' AND '.join('"'+w.replace('"','""')+'"'+('*' if i==len(words)-1 else '') for i,w in enumerate(words)))
  where=' where '+' and '.join(conditions) if conditions else ''
  # Bound expensive common-prefix queries and mark counts honestly.
  budget=10000 if words else None
  sql='select m.*'+(',bm25(search,6.0,3.0,0.5) as score' if words else '')+' from '+base+where
  order={'recent':'m.published desc,m.opaque','popular':'m.favorites desc,m.opaque'}.get(sort,'score,m.opaque' if words else 'm.opaque')
  if words:
   # Fetch only a bounded ranking pool; SQLite's FTS index supplies lexical matching.
   rows=db.execute(sql+' order by '+order+' limit ?',(*params,budget+1)).fetchall();limited=len(rows)>budget;rows=rows[:budget];total=len(rows);subset=rows[page*size:(page+1)*size]
  else:
   total=db.execute('select count(*) from '+base+where,params).fetchone()[0]
   subset=db.execute(sql+' order by '+order+' limit ? offset ?',(*params,size,page*size)).fetchall()
  return {'items':[self.public(r) for r in subset],'total':total,'limited':limited,'has_more':(page+1)*size<total}
