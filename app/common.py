import re,unicodedata
from pathlib import PurePosixPath
REPO='teamsleeping/Lyria-281K'
STOP=set('a an the and or of to in on at for from by with is are was were this that it its be my your our you i me we'.split())
def tokenize(text):
 return [w for w in re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',str(text or '')).casefold(),re.UNICODE) if len(w)>=2 and w not in STOP][:512]
def valid_media_path(path):
 if not isinstance(path,str) or len(path)>200 or '\\' in path:return False
 return bool(re.fullmatch(r'audio/\d{3}/[a-f0-9-]{36}\.m4a',path)) and '..' not in PurePosixPath(path).parts
