"""Build the complete read-only RetroRenderer mirror from a Hexo public tree."""
import argparse
import json
import math
import re
import shutil
import struct
from copy import deepcopy
from html import escape as esc
from itertools import groupby
from pathlib import Path
from urllib.parse import quote
from lxml import html

import render
from catalog import ROOT, PROFILES, absolute, collect, key, permalink, public_root, read

BASE = Path(__file__).resolve().parent
CSS = (BASE/'reader.css').read_text(encoding='utf-8')
NAV = [('index','首页'), ('archives','归档'), ('tags','标签'), ('categories','分类'),
       ('gallery','相册'), ('link','友链'), ('about','关于')]

def put(f, s):
    f.write_text(s, encoding='utf-8')

def markup(e):
    return html.tostring(e, encoding='unicode', with_tail=False)

def inner(e):
    return esc(e.text or '') + ''.join(html.tostring(k, encoding='unicode') for k in e)

def wrap(url, body, cls=''):
    return f'<a class="{cls}" href="{esc(url)}">{body}</a>'

def link(url, title, cls=''):
    return wrap(url, esc(title), cls)

def bar(body):
    return '<div class="bar">' + body + '</div>'

def paper(body):
    return '<div class="paper">' + body + '</div>'

def layout(content):
    return '<main class="layout" id="content-inner">' + content + '</main>'

def numbered(name, i=0):
    return name + (str(i+1) if i else '') + '.html'

def paging(name, i, n):
    prev = link(numbered(name,i-1), '← 上一页') if i else ''
    nxt = link(numbered(name,i+1), '下一页 →') if i+1<n else ''
    return bar(f'{prev}　{i+1} / {n}　{nxt}')

def shell(title, width, body, dark=False, js=''):
    narrow = '.nav a{width:24.8%;padding:4px 0}' if width==320 else ''
    script = f'<script type="text/javascript" src="{js}"></script>' if js else ''
    mode = 'night' if dark else 'day'
    return ('<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN" "http://www.w3.org/TR/html4/loose.dtd">'
            '<html lang="zh-CN"><head><meta http-equiv="Content-Type" content="text/html; charset=UTF-8">'
            f'<meta name="viewport" content="width={width}"><title>{esc(title)} | 地灵殿的书架</title>'
            f'<style type="text/css">{CSS}body{{width:{width}px}}{narrow}</style></head>'
            f'<body class="{mode}">{body}{script}</body></html>')

def asset(assets, name):
    for ext in ['jpg','jpeg','png','webp']:
        f = assets / (name+'.'+ext)
        if f.is_file():
            return '/extra/' + f.name

def clean(source, path, posts, slug, external):
    """Keep text, formatting and an allowlist of links. Ignore author scripts and embeds."""
    doc = deepcopy(source)
    for node in doc.xpath('.//script|.//style|.//noscript|.//a[@class="headerlink"]|.//object|.//embed|.//td[@class="gutter"]'):
        node.drop_tree()
    for node in doc.xpath('.//comment()'):
        node.getparent().remove(node)
    labels, images = [], {}
    for node in list(doc.iterdescendants()):
        tag = node.tag
        attrs = dict(node.attrib)
        node.attrib.clear()
        if tag in ('iframe','audio','video'):
            node.drop_tree()
        elif tag == 'img':
            url = absolute(attrs.get('data-lazy-src') or attrs.get('src',''), path)
            if not url:
                node.drop_tree()
                continue
            label = attrs.get('alt','').strip() or '插图'
            name = slug + '-img-' + key(url)
            external[name] = url
            images[name] = (label, url)
            node.tag = 'a'
            node.set('class','media')
            node.set('href',url)
            node.text = '〔图 · ' + label + ' ↗〕'
        elif tag == 'a':
            href = attrs.get('href','')
            url = absolute(href,path)
            if url and href:
                dest = posts.get(permalink(url))
                node.set('href', dest.text if dest else url)
            elif href.startswith('mailto:') and re.fullmatch(r'mailto:[\w.+-]+@[\w.-]+',href):
                node.set('href',href)
            else:
                node.drop_tag()
        elif tag in ('h1','h2','h3','h4','h5','h6'):
            ident = 's'+str(len(labels))
            node.set('id',ident)
            labels.append(link('#'+ident,node.text_content()))
        elif tag not in ('em','strong','p','br','hr','del','blockquote','pre','code','ul','ol','li','b','i','u','sub','sup'):
            node.drop_tag()
    return doc, labels, images

class Mirror:
    def __init__(self, renderer, device, out, posts, external):
        self.r = renderer
        self.root, self.assets = renderer.root, renderer.assets
        self.width, self.height = PROFILES[device]
        self.base = out/device
        self.device, self.posts, self.external = device, posts, external
        self.recent = sorted(posts.values(), key=lambda p:p.date, reverse=True)
        self.base.mkdir()
        (self.base/'night').mkdir()
        self.cuts = {}
        self.stats = {}

    def page(self, file, title, body):
        switch = ('../' if self.dark else 'night/') + file
        nav = ''.join(link(k+'.html',v) for k,v in NAV) + link(switch,'浅色' if self.dark else '深色')
        home = self.up + '../'
        foot = ('<div class="foot">' + link('index.html','首页 / Home') +
                link(home+'index.html','设备 / Device') + link(ROOT,'原站 ↗') +
                '<br>© StoriedFrisk · ' + self.device.upper() + '</div>')
        js = home+'extras.js' if file in ('index.html','about.html') else ''
        put(self.folder/file,shell(title,self.width,'<div class="nav">'+nav+'</div>'+body+foot,self.dark,js))

    def image(self, name, title, shared=False, banner=False):
        ident = ' id="banner"' if banner else ''
        return f'<img{ident} width="{self.width}" src="{self.up if shared else ""}{name}" alt="{esc(title)}">'

    def header(self, doc, name, background=None, subtitle=None):
        if self.dark:
            return
        head = deepcopy(doc.get_element_by_id('page-header'))
        for node in head.xpath('.//nav|.//script|.//span[contains(@class,"post-meta-pv-cv")]'):
            prev = node.getprevious()
            if prev is not None and prev.get('class')=='post-meta-separator':
                prev.drop_tree()
            node.drop_tree()
        if subtitle:
            head.get_element_by_id('subtitle').text = subtitle
        if background:
            head.set('style',f"background-image:url('{background}')")
        elif 'url(' in head.get('style','') and "url('/img/" not in head.get('style',''):
            head.set('style',"background-image:url('/img/banner.jpg')")
        self.r.block(self.base/name,markup(head))

    def cover(self, post):
        pics = post.card.xpath('.//img')
        if not pics:
            return None
        original = pics[0].get('data-lazy-src') or pics[0].get('src')
        if self.r.file(original):
            return original
        name = 'story' if post.slug=='story' else 'cover-' + post.slug
        self.external[name] = original
        return asset(self.assets,name) or ('/img/blog_C.jpeg' if name=='story' else '/img/elina.jpg')

    def home(self):
        home = read(self.root,'')
        self.header(home,'banner.jpg',subtitle='超前，空前，敢于想象，缜于思量')
        self.header(home,'banner-en.jpg',subtitle='Forward, thinking')
        if not self.dark:
            self.r.block(self.base/'guide.jpg', '<div style="height:50px"><img style="display:block;object-fit:cover;width:50px;height:50px" src="/img/icon.png"></div>')
        items = []
        for post in self.posts.values():
            card = deepcopy(post.card)
            cover = self.cover(post)
            if cover:
                pic = card.xpath('.//img')[0]
                pic.attrib.clear()
                pic.set('class','post-bg')
                pic.set('src',cover)
            meta = card.xpath('.//div[contains(@class,"article-meta-wrap")]')[0]
            meta.set('data-target',' · '+(' / '.join(post.categories) or '阅读'))
            name = post.slug+'-card.jpg'
            self.r.block(self.folder/name,layout('<div class="recent-posts" id="recent-posts">'+markup(card)+'</div>'),self.dark)
            items.append(wrap(numbered(post.slug),self.image(name,post.title)))
        batch = 2 if self.width==320 else 3
        n = math.ceil(len(items)/batch)
        for i in range(n):
            start = ''
            if not i:
                guide = (f'<span id="guide"><span class="avatar"><img width="{self.width}" height="50" src="{self.up}guide.jpg" alt=""></span>'
                         '<span id="message">今天从哪一篇读起呢？</span></span>')
                start = self.image('banner.jpg','地灵殿的书架',True,True)
                start += '<div class="guide">'+wrap('about.html',guide)+'<br>'+link('archives.html',f'共 {len(items)} 篇')+ '　'+link(numbered(self.recent[0].slug),'读最新一篇 →')+'</div>'
            self.page(numbered('index',i),'首页', start+''.join(items[i*batch:(i+1)*batch])+paging('index',i,n))

    def article(self, post, pos):
        slug = post.slug
        head = slug + '-cover.jpg'
        style = post.doc.get_element_by_id('page-header').get('style','')
        cover = self.cover(post) if 'http' in style or 'transparent' in style else None
        self.header(post.doc,head,cover or ('/img/banner.jpg' if 'transparent' in style else None))
        doc, labels, images = clean(post.doc.get_element_by_id('article-container'),post.path,
                                    self.posts,slug,self.external)
        original = link(ROOT+quote(post.path,safe='/,')+'/','原文 ↗')
        change = bar(link(numbered(slug),'图像版')+original)
        toc = '<div class="toc">'+''.join(labels)+'</div>' if len(labels)>1 else ''
        further = ''
        if pos:
            further += link(numbered(self.recent[pos-1].slug),'← '+self.recent[pos-1].title,'chip')
        if pos+1 < len(self.recent):
            further += link(numbered(self.recent[pos+1].slug),self.recent[pos+1].title+' →','chip')
        body = inner(doc)
        self.page(post.text,post.title,change+paper('<h1>'+esc(post.title)+'</h1>'+esc(post.date)+
            toc+'<div id="prose">'+body+'</div>')+change+paper(further))
        for name,(label,url) in images.items():
            path = asset(self.assets,name)
            if not path and url.startswith(ROOT) and self.r.file(url.removeprefix(ROOT)):
                path = '/'+url.removeprefix(ROOT)
            if path:
                for a in doc.xpath('.//a[@class="media" and @href=$url]',url=url):
                    thumb = html.Element('img',src=path,alt=label)
                    a.insert(0,thumb)
        self.r.render(layout('<div id="post"><article class="post-content" id="article-container">'+inner(doc)+'</article></div>'),self.dark)
        cuts = self.r.cuts()
        if self.dark and cuts != self.cuts[slug]:
            raise ValueError('Light and dark line breaks differ: '+slug)
        self.cuts[slug] = cuts
        pieces = []
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            file = f'{slug}-{i}.png'
            self.r.shot(self.folder/file,a,b-a)
            pieces.append(self.image(file,post.title+' '+str(i+1)))
        n = math.ceil(len(pieces)/2)
        for i in range(n):
            start = self.image(head,post.title,True) if not i else ''
            control = bar(link(post.text,'纯文字 / 链接')+original)
            self.page(numbered(slug,i),post.title,start+control+''.join(pieces[i*2:i*2+2])+
                      paging(slug,i,n)+(paper(further) if i==n-1 else ''))
        self.stats[slug] = dict(title=post.title,tiles=len(pieces),pages=n)
        print(self.device,self.folder.name,post.title,n,flush=True)

    def row(self, post):
        return wrap(numbered(post.slug),'<span class="date">'+esc(post.date)+'</span>'+esc(post.title),'chip')

    def indexes(self):
        for name,title in NAV[1:]:
            src = 'Gallery' if name=='gallery' else name
            doc = read(self.root,src)
            self.header(doc,name+'.jpg')
            banner = self.image(name+'.jpg',title,True)
            body = ''
            if name=='archives':
                for year,entries in groupby(self.recent,key=lambda v:v.date[:4]):
                    body += '<h2>'+esc(year)+'</h2>'+''.join(self.row(p) for p in entries)
            elif name in ('tags','categories'):
                groups = {}
                for post in self.recent:
                    for label in getattr(post,name):
                        groups.setdefault(label,[]).append(post)
                for label,posts in groups.items():
                    file = name+'-'+key(label)+'.html'
                    body += link(file,f'{label} · {len(posts)} 篇','chip')
                    self.page(file,label,banner+paper(link(name+'.html','← '+title)+'<h1>'+esc(label)+'</h1>'+
                              ''.join(self.row(p) for p in posts)))
            elif name=='gallery':
                body = self.gallery(doc)
            else:
                source = deepcopy(doc.get_element_by_id('article-container'))
                for age in source.xpath('.//*[@id="site-age-card"]'):
                    age.drop_tree()
                    body += '<div id="age">本站始于 2024 年 8 月 7 日</div>'
                for item in source.xpath('.//div[@class="flink-list-item"]'):
                    anchor = item.xpath('.//a')[0]
                    label = ' · '.join(e.text_content().strip() for e in item.xpath('.//div[@class="flink-item-name" or @class="flink-item-desc"]'))
                    anchor[:] = []
                    anchor.text = label
                    item.tag = 'p'
                info,_,_ = clean(source,src,self.posts,name,self.external)
                body += inner(info)+bar(link(ROOT+src+'/','打开原页 ↗'))
            self.page(name+'.html',title,banner+paper(body))

    def gallery(self, doc):
        body = ''
        for j,group in enumerate(doc.xpath('//details[.//div[@class="gallery-data"]]')):
            title = group.xpath('.//summary')[0].text_content().strip()
            data = json.loads(group.xpath('.//div[@class="gallery-data"]')[0].text)
            file, banner = f'group{j}.html', f'group{j}.jpg'
            cover = ['hidannoaria.jpg','murasame.jpg'][j%2]
            if not self.dark:
                self.r.block(self.base/banner, f'<header id="page-header" class="not-home-page" style="background-image:url(/img/{cover})"><div id="page-site-info"><h1 id="site-title">{esc(title)}</h1></div></header>')
            body += link(file,f'{title} · {len(data)} 张','chip')
            urls = ''
            for i,item in enumerate(data):
                url = absolute(item['url'],'Gallery')
                if not url:
                    continue
                name = f'album-{j}-{i+1}'
                self.external[name] = url
                path = asset(self.assets,name)
                if path:
                    if not self.dark:
                        self.r.block(self.base/(name+'.jpg'),f'<img style="display:block;width:100%;height:auto;max-height:{self.height}px;object-fit:contain" src="{path}">')
                    self.page(name+'.html',title,self.image(name+'.jpg',title,True)+bar(link(file,'返回相册')+link(url,'原图 ↗')))
                    urls += link(name+'.html',f'{i+1:02d} · 查看本地图','chip')
                else:
                    urls += link(url,f'{i+1:02d} · 外部原图 ↗','chip')
            self.page(file,title,self.image(banner,title,True)+bar(link('gallery.html','返回相册'))+
                      paper('<h1>'+esc(title)+'</h1>外部原图需要联网。'+urls))
        return body

    def run(self):
        for self.dark in (False,True):
            self.up = '../' if self.dark else ''
            self.folder = self.base/'night' if self.dark else self.base
            self.home()
            for pos,post in enumerate(self.recent):
                self.article(post,pos)
            self.indexes()
        return self.stats

def main():
    p = argparse.ArgumentParser()
    p.add_argument('public',type=Path)
    p.add_argument('--out',type=Path,default=BASE/'dist')
    p.add_argument('--assets',type=Path,default=BASE/'assets')
    args = p.parse_args()
    src,out,assets = public_root(args.public),args.out.resolve(),args.assets.resolve()
    if any(out==d or d in out.parents or out in d.parents for d in (src,assets)):
        raise SystemExit('Choose an output directory separate from inputs')
    if out.exists() and any(out.iterdir()):
        raise SystemExit('Choose a fresh --out directory')
    posts = collect(src)
    out.mkdir(parents=True,exist_ok=True)
    external,report = {},{}
    for device,(width,height) in PROFILES.items():
        with render.session(width,height) as cdp:
            r = render.Renderer(cdp,src,assets,width,height)
            report[device] = Mirror(r,device,out,posts,external).run()
    put(out/'index.html',shell('设备选择',320,
        '<img src="3ds/banner.jpg" width="320" alt="地灵殿的书架">'+paper(
        '<h1>选择设备 · Device</h1>'+link('3ds/index.html','Nintendo 3DS　320 px →','chip')+
        link('wiiu/index.html','Wii U　854 px →','chip')+
        f'<p>共 {len(posts)} 篇文章 · 归档 · 相册</p><p>点击深色切换夜间阅读。图片中的链接请在纯文字版打开。↗ 表示外部网页。</p>')))
    put(out/'.nojekyll','')
    shutil.copyfile(BASE/'extras.js',out/'extras.js')
    for suffix,data in [('assets',external),('report',report)]:
        put(out.parent/(out.name+'-'+suffix+'.json'),json.dumps(data,ensure_ascii=False,indent=2))
    favicon = src/'img/favicon.png'
    if favicon.exists() and favicon.read_bytes().startswith(b'\x89PNG'):
        data = favicon.read_bytes()
        w,h = struct.unpack('>II',data[16:24])
        if max(w,h)<=256:
            (out/'favicon.ico').write_bytes(struct.pack('<HHHBBBBHHII',0,1,1,w%256,h%256,0,0,1,32,len(data),22)+data)

if __name__ == '__main__':
    main()
