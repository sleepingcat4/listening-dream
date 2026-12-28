import httpx,pytest
from fastapi.testclient import TestClient
from app import main
class Chunks(httpx.AsyncByteStream):
 async def __aiter__(self):yield b'audio-fixture'
@pytest.fixture
def client(catalog,monkeypatch):
 monkeypatch.setattr(main,'INDEX',catalog)
 with TestClient(main.app) as c:yield c
def transport(client,handler):
 async def replace():
  await main.app.state.client.aclose();main.app.state.client=httpx.AsyncClient(transport=httpx.MockTransport(handler))
 client.portal.call(replace)
def test_health_validation_and_security_headers(client):
 assert client.get('/api/health').json()['indexed']==3
 for query in ('vocals=bad','length=bad','sort=bad','page=-1','q='+('x'*161)):
  assert client.get('/api/search?'+query).status_code==422
 assert client.get('/media/bad').status_code==404
 assert "default-src 'self'" in client.get('/').headers['content-security-policy']
 assert '/assets/app.js' in client.get('/').text
def test_bounded_audio_ranges_mask_origin(client):
 seen=[]
 def upstream(r):
  seen.append(r)
  if len(seen)==1:return httpx.Response(302,headers={'Location':'https://cas-bridge.xethub.hf.co/file?signed=secret'})
  return httpx.Response(206,stream=Chunks(),headers={'Content-Range':'bytes 0-12/20000000','Accept-Ranges':'bytes','Set-Cookie':'token=secret','Link':'https://huggingface.co/source'})
 transport(client,upstream);opaque=client.get('/api/search').json()['items'][0]['id'];r=client.get('/media/'+opaque,headers={'Range':'bytes=0-'})
 assert r.status_code==206 and r.content==b'audio-fixture'
 assert seen[0].headers['range']=='bytes=0-8388607'
 assert r.headers['content-type'].startswith('audio/')
 assert r.headers['content-disposition']=='inline' and r.headers['cache-control']=='private, no-store'
 assert not any(key in r.headers for key in ('location','set-cookie'))
 assert r.headers['link']=='<https://listening-dream.sleeping-ai.com/track/'+opaque+'>; rel="canonical"'
 assert r.headers['x-robots-tag']=='noindex, follow'
 assert 'signed' not in str(r.headers) and not any('authorization' in req.headers for req in seen)
 assert main.app.state.media_slots._value==32
def test_head_releases_slot(client):
 transport(client,lambda r:httpx.Response(200,headers={'Content-Length':'20000000'}));opaque=client.get('/api/search').json()['items'][0]['id'];r=client.head('/media/'+opaque)
 assert r.status_code==200 and not r.content and main.app.state.media_slots._value==32
def test_bad_redirect_and_nonrange_reply_fail_closed(client):
 transport(client,lambda r:httpx.Response(302,headers={'Location':'http://127.0.0.1/private'}));opaque=client.get('/api/search').json()['items'][0]['id']
 assert client.get('/media/'+opaque).status_code==502
 transport(client,lambda r:httpx.Response(200,stream=Chunks()))
 assert client.get('/media/'+opaque).status_code==502 and main.app.state.media_slots._value==32
def test_range_validation():
 for value in ('bytes=4-1','bytes=0-1,4-5','invalid','bytes=-'):
  with pytest.raises(main.HTTPException):main.bounded_range(value,True)
 assert main.bounded_range('bytes=-999999999',True)=='bytes=-8388608'
 assert not main.allowed_upstream('https://huggingface.co.evil.org/file')
