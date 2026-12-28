import json
from urllib.error import HTTPError
from email.message import Message
from unittest.mock import Mock,patch
import pytest
from deploy import resolver

def configured(catalog,tmp_path,monkeypatch):
 monkeypatch.setattr(resolver,'ROOT',catalog);credential=tmp_path/'credentials';credential.mkdir();(credential/'hf-token').write_text('test-only-token');monkeypatch.setenv('CREDENTIALS_DIRECTORY',str(credential));return resolver.Resolver()
def test_resolver_scopes_auth_to_fixed_hf_catalog(catalog,tmp_path,monkeypatch):
 r=configured(catalog,tmp_path,monkeypatch)
 import sqlite3
 db=sqlite3.connect(catalog/'catalog.sqlite3');ident=db.execute('select opaque from media limit 1').fetchone()[0];db.close()
 headers=Message();headers['Location']='https://us.aws.cdn.hf.co/file?signed=temporary';opener=Mock();opener.open.side_effect=HTTPError('https://huggingface.co/source',302,'redirect',headers,None)
 with patch('deploy.resolver.build_opener',return_value=opener):
  url=r.resolve(ident);assert url.startswith('https://us.aws.cdn.hf.co/');assert r.resolve(ident)==url
 request=opener.open.call_args.args[0];assert request.get_method()=='HEAD';assert request.get_header('Authorization')=='Bearer test-only-token';assert request.full_url.startswith('https://huggingface.co/datasets/teamsleeping/Lyria-281K/resolve/');assert opener.open.call_count==1
 assert 'test-only-token' not in url

def test_resolver_rejects_unknown_ids_and_untrusted_redirects(catalog,tmp_path,monkeypatch):
 r=configured(catalog,tmp_path,monkeypatch)
 with pytest.raises(ValueError):r.resolve('https://evil.com/')
 with pytest.raises(ValueError):r.resolve('f'*24)
 import sqlite3
 db=sqlite3.connect(catalog/'catalog.sqlite3');ident=db.execute('select opaque from media limit 1').fetchone()[0];db.close()
 headers=Message();headers['Location']='http://127.0.0.1/private';opener=Mock();opener.open.side_effect=HTTPError('https://huggingface.co/source',302,'redirect',headers,None)
 with patch('deploy.resolver.build_opener',return_value=opener):
  with pytest.raises(ValueError):r.resolve(ident)
 assert opener.open.call_count==1

def test_ai_cover_resolver_uses_pinned_repo_and_rejects_metadata(catalog,tmp_path,monkeypatch):
 import sqlite3
 db=sqlite3.connect(catalog/'catalog.sqlite3')
 db.execute("insert into media(opaque,path,title,source,revision) values(?,?,?,?,?)",('e'*24,'songs/12345678-1111-2222-3333-444444444444/audio.m4a','Original','ai-cover','c'*40))
 db.execute("insert into media(opaque,path,title,source,revision) values(?,?,?,?,?)",('f'*24,'metadata/song','Metadata','mureka','b'*40));db.commit();db.close()
 r=configured(catalog,tmp_path,monkeypatch);headers=Message();headers['Location']='https://us.aws.cdn.hf.co/cover';opener=Mock();opener.open.side_effect=HTTPError('https://huggingface.co/source',302,'redirect',headers,None)
 with patch('deploy.resolver.build_opener',return_value=opener):
  assert r.resolve('e'*24)=='https://us.aws.cdn.hf.co/cover'
  with pytest.raises(ValueError):r.resolve('f'*24)
 assert '/datasets/teamsleeping/AI-Cover/resolve/'+('c'*40)+'/songs/' in opener.open.call_args.args[0].full_url
 assert opener.open.call_count==1
