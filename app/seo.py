"""Server-rendered collection and track discovery, shared by people and crawlers."""
import html,re
from xml.sax.saxutils import escape
BASE='https://listening-dream.sleeping-ai.com'
NAMES={'lyria':'Lyria','ai-cover':'AI-Cover','mureka':'Mureka'}
def e(value):return html.escape(str(value or ''),quote=True)
def nav():return '<nav class="collection-nav" aria-label="Music collections">'+''.join(f'<a href="/collections/{k}">{v}</a>' for k,v in NAMES.items())+'</nav>'
def external(item):
 url=item.get('external_url')
 if not url:return ''
 return f'<a class="details" href="{e(url)}" target="_blank" rel="noopener noreferrer">Open {e(url.split(".")[-1].upper())} ↗</a>'
def cards(items):
 return ''.join(f'<article class="track"><div class="track-info"><span class="eyebrow">{e(NAMES.get(i["source"]))} · {"LISTEN" if i["playable"] else "AUDIO LINK" if i.get("external_url") else "AUDIO NOT FOUND"}</span><a class="track-title" href="/track/{i["id"]}">{e(i["title"])}</a><p class="prompt">{e(i["prompt"])}</p>{external(i)}</div></article>' for i in items)
def shell(title,description,path,body):
 return f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} · Listening Dream · Sleeping AI</title><meta name="description" content="{e(description[:180])}"><meta name="robots" content="index,follow"><link rel="canonical" href="{BASE}{e(path)}"><meta property="og:title" content="{e(title)} · Listening Dream"><meta property="og:description" content="{e(description[:180])}"><meta property="og:url" content="{BASE}{e(path)}"><meta property="og:type" content="website"><link rel="icon" href="/assets/favicon.svg"><link rel="stylesheet" href="/assets/style.css"></head><body><header><a class="parent" href="/">Listening Dream</a><a href="https://www.sleeping-ai.com/">Sleeping AI ↗</a></header><main>{nav()}<section class="collection-page">{body}</section></main><footer><span>Listening Dream <small>by Sleeping AI</small></span><a href="/">Search the collection →</a></footer></body></html>'
def home(template,index,params):
 source=params.get('source','all');source=source if source in NAMES else 'all'
 items=index.search(size=12,source=source)['items']
 template=template.replace('<div id="results" class="grid" aria-busy="true"></div>','<div id="results" class="grid" aria-busy="true">'+cards(items)+'</div>')
 template=template.replace('</main>',nav()+'</main>')
 template=template.replace('Enable JavaScript to search and listen.','Browse the collection links to discover tracks. Enable JavaScript for live search and the in-app player.')
 if params:template=template.replace('content="index,follow"','content="noindex,follow"')
 return template
def collection(index,source,page):
 if source not in NAMES:return None
 data=index.search(page=page-1,size=24,source=source)
 if not data['items']:return None
 path='/collections/'+source;canonical=path+(f'?page={page}' if page>1 else '')
 note='Search titles, model labels, tags and moods. MP3 and M4A links open on Mureka in a new tab.' if source=='mureka' else 'Explore titles and sound prompts, and listen inside Listening Dream.'
 body=f'<p class="eyebrow">THE COLLECTIONS</p><h1>{NAMES[source]}</h1><p>{data["total"]:,} tracks · {e(note)}</p><a class="outline" href="/?source={source}">Search {NAMES[source]} →</a><div class="grid">'+cards(data['items'])+'</div><nav class="collection-nav" aria-label="Pages">'
 if page>1:body+=f'<a href="{path}{"?page="+str(page-1) if page>2 else ""}">← Previous</a>'
 if data['has_more']:body+=f'<a href="{path}?page={page+1}">Next →</a>'
 return shell(NAMES[source]+(f' · Page {page}' if page>1 else ''),note,canonical,body+'</nav>')
def track(index,ident):
 if not re.fullmatch('[a-f0-9]{24}',ident):return None
 row=index.media(ident)
 if row is None:return None
 item=index.public(row);source=item['source'];body=f'<p class="eyebrow">{e(NAMES[source])}</p><h1>{e(item["title"])}</h1><p class="track-description">{e(item["prompt"])}</p>'
 if item['playable']:body+=f'<audio controls preload="none" controlslist="nodownload" src="/media/{ident}"></audio>'
 elif item['external_url']:body+=external(item)
 else:body+='<p>Audio not found.</p>'
 body+=f'<p><a href="/collections/{source}">Explore {NAMES[source]} →</a></p>'
 return shell(item['title'],item['prompt'] or 'Discover this track on Listening Dream.','/track/'+ident,body)
def sitemap(index):
 # Index finite collection entry points; paginated HTML links expose individual tracks.
 urls=[BASE+'/']+[BASE+'/collections/'+key for key,count in index.stats()['sources'].items() if count and key in NAMES]
 return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+escape(url)+'</loc></url>' for url in urls)+'</urlset>'

def sitemap_index(index):
 pages=(index.stats()['total']+9999)//10000
 urls=[BASE+'/sitemaps/collections.xml']+[BASE+f'/sitemaps/tracks-{page}.xml' for page in range(1,pages+1)]
 return '<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<sitemap><loc>'+escape(url)+'</loc></sitemap>' for url in urls)+'</sitemapindex>'
def track_sitemap(index,page):
 if page<1 or page>(index.stats()['total']+9999)//10000:return None
 rows=index.db().execute('select opaque from media order by opaque limit 10000 offset ?',((page-1)*10000,))
 return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+BASE+'/track/'+row[0]+'</loc></url>' for row in rows)+'</urlset>'
