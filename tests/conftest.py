import sqlite3,sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.build_index import create,add,finish
@pytest.fixture
def catalog(tmp_path):
 db=sqlite3.connect(tmp_path/'catalog.sqlite3');create(db)
 rows=[{'title':'Dreamy Piano','sound_prompt':'ambient piano soft atmosphere','duration':30,'created_at':'2026-01-03T00:00:00Z','metadata':{'has_vocals':False},'favorite_count':4},
 {'title':'City Lights','metadata':{'operation':{'sound_prompt':'electronic night synthwave'},'duration':{'status':'completed','value':'120'},'lyrics':{'status':'completed','value':{'text':'fictional fixture starlight phrase'}},'has_vocals':True},'created_at':'2026-01-02T00:00:00Z','favorite_count':12},
 {'title':'Jazz Café','sound_prompt':'warm acoustic piano jazz','duration':{'status':'not_requested'},'metadata':{'has_vocals':None},'favorite_count':1}]
 for i,row in enumerate(rows):add(db,row,'audio/000/'+str(i).zfill(8)+'-1111-2222-3333-444444444444.m4a')
 finish(db,tmp_path,'a'*40);return tmp_path
