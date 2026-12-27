"""Copies new Place of Escape essays from Substack to the Press page.

Safe by design: existing essay pages are never rewritten, nothing is ever
deleted, and any problem stops the run before a file is touched.
Only the block between the essays:start / essays:end markers changes.
"""
import html, os, re, sys, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

FEED = os.environ.get("FEED", "https://therealautumnrenae.substack.com/feed")
HOST = "https://therealautumnrenae.substack.com/"
BASE = "press/place-of-escape"
TEMPLATE = BASE + "/what-if-there-was-a-world-with-no/index.html"
SITE = "https://rootedandwrittenco.com/"
E = lambda t: html.escape(t, quote=True)

KEEP = {"p","h2","h3","h4","em","strong","b","i","u","s","blockquote","ul","ol","li","hr","br","a","figure","figcaption","img","pre","code","sup","sub"}
DROP = {"script","style","iframe","form","button","svg","input","object","embed","video","audio"}
VOID = {"br","hr","img"}

class Clean(HTMLParser):
    """Keeps text formatting and pictures; removes scripts, widgets and styling."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.out=[]; self.skip=0; self.stack=[]
    def handle_starttag(self, t, attrs):
        a=dict(attrs)
        if self.skip:
            if t not in VOID | {"input","embed"}: self.skip+=1
            return
        if t in DROP or "subscription-widget" in (a.get("class") or "") or "button-wrapper" in (a.get("class") or ""):
            if t not in {"input","embed"}: self.skip=1
            return
        if t=="h1": t="h2"
        if t not in KEEP: return
        at=""
        if t=="a":
            u=a.get("href") or ""
            if not re.match(r"(https?:|mailto:)",u): u=HOST
            at=f' href="{E(u)}" rel="noopener"'
        if t=="img":
            u=a.get("src") or ""
            if not u.startswith("https://"): return
            at=f' src="{E(u)}" alt="{E(a.get("alt") or "")}" loading="lazy" decoding="async"'
        self.out.append(f"<{t}{at}>")
        if t not in VOID: self.stack.append(t)
    def handle_startendtag(self, t, attrs):
        if t in VOID: self.handle_starttag(t, attrs)
    def handle_endtag(self, t):
        if self.skip:
            if t not in VOID: self.skip-=1
            return
        if t=="h1": t="h2"
        if t in VOID or t not in self.stack: return
        while self.stack:
            x=self.stack.pop(); self.out.append(f"</{x}>")
            if x==t: break
    def handle_data(self, d):
        if not self.skip: self.out.append(html.escape(d, quote=False))

def clean(h):
    c=Clean(); c.feed(h); c.close()
    while c.stack: c.out.append(f"</{c.stack.pop()}>")
    return re.sub(r"<p>\s*</p>","","".join(c.out))

def day(d): return f"{d:%B} {d.day}, {d.year}"

def load():
    if os.path.exists(FEED): raw=open(FEED,"rb").read()
    else:
        r=urllib.request.Request(FEED,headers={"User-Agent":"Mozilla/5.0 (RootedAndWritten essay sync)"})
        raw=urllib.request.urlopen(r,timeout=30).read()
    ns="{http://purl.org/rss/1.0/modules/content/}encoded"; items=[]
    for i in ET.fromstring(raw).iter("item"):
        link=(i.findtext("link") or "").split("?")[0]
        m=re.fullmatch(re.escape(HOST)+r"p/([a-z0-9-]+)",link)
        body=i.findtext(ns) or ""
        if not m or not body.strip(): continue
        text=re.sub("<[^>]+>"," ",body); enc=i.find("enclosure")
        img=enc.get("url") if enc is not None and (enc.get("type") or "").startswith("image") else ""
        items.append(dict(slug=m[1],link=link,title=(i.findtext("title") or "").strip(),sub=(i.findtext("description") or "").strip(),
            date=parsedate_to_datetime(i.findtext("pubDate")),body=body,img=img if img.startswith("https://") else "",
            mins=max(1,round(len(text.split())/238))))
    return items

def between(s,a,b,new):
    i=s.index(a)+len(a); j=s.index(b,i); return s[:i]+new+s[j:]

def essay_page(t,p,num):
    tl=re.search(r'<h1 class="poe-article-title"[^>]*>(.*?)</h1>',t)[1]
    sub=re.search(r'<p class="poe-article-sub"[^>]*>(.*?)</p>',t)[1]
    # function replacements, so characters in a title are never read as patterns
    s=between(t,'<div class="poe-prose" itemprop="articleBody">','\n        </div>\n        \n        <p class="poe-source">',"\n"+clean(p["body"]))
    s=s.replace(tl,E(p["title"])).replace(sub,E(p["sub"])).replace(HOST+"p/what-if-there-was-a-world-with-no",p["link"])
    s=s.replace(SITE+BASE+"/what-if-there-was-a-world-with-no/",f"{SITE}{BASE}/{p['slug']}/")
    s=re.sub(r"No\. \d+ · [A-Z][a-z]+ \d{4}",lambda m:f"No. {num:02d} · {p['date']:%B %Y}",s)
    s=re.sub(r"2026-12-22T17:37:36\+00:00",lambda m:p["date"].isoformat(),s)
    s=s.replace("December 22, 2026",day(p["date"])).replace("4 min read",f"{p['mins']} min read")
    pic=E(p["img"] or SITE+"assets/brand/place-of-escape-logo.jpg")
    return re.sub(r'(<meta (?:property="og:image"|name="twitter:image") content=")[^"]*',lambda m:m[1]+pic,s)

def info(slug):
    """Reads an essay's details back from its page, so the archive never depends on the feed's length."""
    s=open(f"{BASE}/{slug}/index.html",encoding="utf-8").read(); g=lambda r:re.search(r,s,re.S)[1]
    img=g(r'property="og:image" content="([^"]*)"')
    if slug=="what-if-there-was-a-world-with-no": img="../assets/preview/collage.jpg"
    return dict(slug=slug,title=g(r'<h1 class="poe-article-title"[^>]*>(.*?)</h1>'),sub=g(r'<p class="poe-article-sub"[^>]*>(.*?)</p>'),
        iso=g(r'datetime="([^"]*)" itemprop="datePublished"'),day=g(r'itemprop="datePublished">(.*?)</time>'),mins=g(r'>(\d+) min read'),img=img)

def press_block(es):
    f=es[0]; u=f"../press/place-of-escape/{f['slug']}/"
    dot='<span aria-hidden="true">·</span>'
    out=f'''
        <article class="poe-featured has-cover">
          <a class="poe-featured-art" href="{u}" tabindex="-1" aria-hidden="true"><img class="poe-cover" src="{f['img']}" alt="" decoding="async"></a>
          <div class="poe-featured-text">
            <p class="poe-kicker">Latest essay</p>
            <h3 class="poe-featured-title"><a href="{u}">{f['title']}</a></h3>
            <p class="poe-featured-sub">{f['sub']}</p>
            <p class="poe-byline"><span class="poe-nowrap">By Autumn Renae</span> {dot} <time class="poe-nowrap" datetime="{f['iso'][:10]}">{f['day']}</time> {dot} <span class="poe-nowrap">{f['mins']} min read</span></p>
            
            <a class="btn btn-silver" href="{u}">Read more</a>
          </div>
        </article>

        <div class="poe-archive" aria-labelledby="poe-archive-title">
          <div class="poe-rule-head"><h3 id="poe-archive-title" class="poe-kicker">The archive</h3></div>
'''
    if len(es)==1:
        out+='          <p class="poe-archive-empty">The archive begins with the essay above. Future essays will be collected here, newest first.</p>\n'
    else:
        out+='          <ol class="poe-archive-list">\n'
        for e in es[1:]:
            mon,d,_=e["day"].replace(",","").split()
            out+=f'''            <li><time datetime="{e['iso'][:10]}">{mon[:3]} {d}, {e['iso'][:4]}</time><a href="../press/place-of-escape/{e['slug']}/"><span class="poe-row-title">{e['title']}</span><span class="poe-row-sub">{e['sub']}</span></a></li>\n'''
        out+='          </ol>\n'
    return out+'        </div>\n        '

def main():
    items=load()
    if not items: sys.exit("The feed had no readable essays, so nothing was changed.")
    template=open(TEMPLATE,encoding="utf-8").read()
    have={d for d in os.listdir(BASE) if os.path.exists(f"{BASE}/{d}/index.html")}
    new=sorted((p for p in items if p["slug"] not in have),key=lambda p:p["date"])
    if not new: print("No new essays."); return
    pages={p["slug"]:essay_page(template,p,len(have)+n) for n,p in enumerate(new,1)}
    press=open("press/index.html",encoding="utf-8").read(); smap=open("sitemap.xml",encoding="utf-8").read()
    assert "<!-- essays:start -->" in press and "<!-- essays:end -->" in press, "Press page markers are missing"
    for slug,page in pages.items():
        os.makedirs(f"{BASE}/{slug}"); open(f"{BASE}/{slug}/index.html","w",encoding="utf-8").write(page)
    es=sorted((info(s) for s in have|set(pages)),key=lambda e:e["iso"],reverse=True)
    open("press/index.html","w",encoding="utf-8").write(between(press,"<!-- essays:start -->","<!-- essays:end -->",press_block(es)))
    smap=re.sub(r"(/press/</loc><lastmod>)[^<]*",lambda m:m[1]+es[0]["iso"][:10],smap)
    smap=smap.replace("</urlset>","".join(f'  <url><loc>{SITE}{BASE}/{p["slug"]}/</loc><lastmod>{p["date"]:%Y-%m-%d}</lastmod><priority>0.6</priority></url>\n' for p in new)+"</urlset>")
    open("sitemap.xml","w",encoding="utf-8").write(smap)
    print("Added:",", ".join(pages))

if __name__=="__main__": main()
