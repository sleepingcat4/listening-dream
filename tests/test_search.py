import math
from app.search import SearchIndex
from app.common import valid_media_path
from scripts.build_index import normalize,unwrap

def test_title_prompt_lyrics_and_prefix(catalog):
 index=SearchIndex(catalog)
 assert index.search('piano')['total']==2
 assert index.search('ambient pia')['items'][0]['title']=='Dreamy Piano'
 assert index.search('starlight')['items'][0]['title']=='City Lights'
 assert index.search('cafe')['items'][0]['title']=='Jazz Café'
 assert 'piano' in index.suggest('pi')
 assert 'cafe' in index.suggest('café')
def test_filters_and_nulls(catalog):
 index=SearchIndex(catalog)
 assert index.search(vocals='yes')['total']==1
 assert index.search(vocals='no')['items'][0]['title']=='Dreamy Piano'
 assert index.search(vocals='unknown')['items'][0]['title']=='Jazz Café'
 assert index.search(length='unknown')['total']==1
 assert index.search(length='short')['total']==1
 assert index.search(length='medium')['total']==1
 assert index.search(length='long')['total']==0
 assert index.search('piano',vocals='yes')['total']==0
def test_sort_pagination_and_public_fields(catalog):
 index=SearchIndex(catalog)
 assert index.search(sort='popular')['items'][0]['title']=='City Lights'
 assert index.search('piano',sort='recent')['items'][0]['title']=='Dreamy Piano'
 a=index.search(size=2);b=index.search(size=2,page=1)
 assert a['has_more'] and len(b['items'])==1
 assert not {x['id'] for x in a['items']}&{x['id'] for x in b['items']}
 for row in a['items']:
  assert not {'path','lyrics','author','source_url'}&row.keys()
  assert row['media_url'].startswith('/media/')
 assert index.search("'; DROP TABLE media;--")['total']==0
 assert index.stats()['total']==3
def test_status_wrappers_and_duration():
 assert unwrap({'status':'not_requested','value':'misleading'}) is None
 path='audio/000/00000000-1111-2222-3333-444444444444.m4a'
 r=normalize({'duration':'NaN','lyrics':{'status':'failed','value':'not lyrics'}},path)
 assert r['duration'] is None and r['lyrics']=='' and r['title']=='Untitled dream'
def test_fixed_audio_path_scope():
 assert valid_media_path('audio/001/00000000-1111-2222-3333-444444444444.m4a')
 for path in ('../etc/passwd','audio/000/../../x.m4a','https://evil.org/a.m4a','audio/000/a.mp3','audio/000/a.m4a'):
  assert not valid_media_path(path)
