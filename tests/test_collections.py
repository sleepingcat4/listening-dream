import json,sqlite3
from fastapi.testclient import TestClient
from app import main
from app.search import SearchIndex
from scripts.refresh_collections import rebuild

def test_source_membership_metadata_only_and_crawlable_pages(catalog,tmp_path,monkeypatch):
 out=tmp_path/'combined'
 snapshots={'mureka':('b'*40,[{'song_id':'song-one','title':'Midnight Motion','model':'V9.6','tags':['dance'],'duration_seconds':120}]),'ai-cover':('c'*40,[{'id':'12345678-1111-2222-3333-444444444444','title':'Original Dream','model':'Lyria 4','audio_sha256':'d'*64,'prompt':'Original ambient music','duration_seconds':100,'generated_lyrics':'original fixture words'}])}
 rebuild(catalog,out,snapshots);index=SearchIndex(out)
 assert index.stats()['sources']=={'lyria':3,'mureka':1,'ai-cover':1}
 mureka=index.search(source='mureka')['items'];assert len(mureka)==1 and mureka[0]['media_url'] is None and not mureka[0]['playable']
 cover=index.search(source='ai-cover')['items'][0];assert cover['playable'] and cover['media_url'].startswith('/media/')
 assert index.search('dance',source='mureka')['total']==1
 monkeypatch.setattr(main,'INDEX',out)
 with TestClient(main.app) as client:
  assert client.get('/api/search?source=bad').status_code==422
  assert client.get('/media/'+mureka[0]['id']).status_code==404
  home=client.get('/');assert 'href="/track/' in home.text and 'href="/collections/mureka"' in home.text
  assert home.text==client.get('/',headers={'User-Agent':'Googlebot'}).text
  assert 'content="noindex,follow"' in client.get('/?q=dream').text
  assert 'Audio not found' in client.get('/track/'+mureka[0]['id']).text
  assert '<audio ' in client.get('/track/'+cover['id']).text
  assert client.get('/collections/mureka?page=2').status_code==404
  assert client.get('/collections/unknown').status_code==404
  assert '/collections/ai-cover' in client.get('/sitemaps/collections.xml').text
  assert '/sitemaps/tracks-1.xml' in client.get('/sitemap.xml').text
  assert '/track/'+cover['id'] in client.get('/sitemaps/tracks-1.xml').text
  assert client.get('/sitemaps/tracks-0.xml').status_code==404
  assert '/sitemap.xml' in client.get('/robots.txt').text

def test_mureka_external_links(catalog,tmp_path,monkeypatch):
 import pytest
 from scripts.mureka_links import attach_links
 out=tmp_path/'linked'
 rebuild(catalog,out,{'mureka':('b'*40,[{'song_id':str(i),'title':str(i)} for i in range(3)])})
 csv=tmp_path/'links.csv'
 prefix='https://static-cos.mureka.ai/cos-prod/'
 content=f'song_id,format,media_url\n1,m4a,{prefix}b.m4a\n2,unresolved,\n0,mp3,{prefix}a.mp3\n'
 for bad in [content.replace('mureka.ai','example.com'),content.replace('0,mp3','1,mp3'),content.split('0,mp3')[0]]:
  csv.write_text(bad)
  with pytest.raises(ValueError):attach_links(out/'catalog.sqlite3',csv)
 csv.write_text(content)
 assert attach_links(out/'catalog.sqlite3',csv)=={'mp3':1,'m4a':1,'unresolved':1}
 monkeypatch.setattr(main,'INDEX',out)
 with TestClient(main.app) as client:
  items=client.get('/api/search?source=mureka').json()['items']
  page=client.get('/collections/mureka').text
  assert 'Open MP3' in page and 'Open M4A' in page and 'AUDIO NOT FOUND' in page
  for item in items:
   url=[prefix+'a.mp3',prefix+'b.m4a',None][int(item['title'])]
   assert item['external_url']==url
   track=client.get('/track/'+item['id']).text
   assert (url or 'Audio not found') in track
   assert client.get('/media/'+item['id']).status_code==404
