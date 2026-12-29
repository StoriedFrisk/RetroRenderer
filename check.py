"""Check the complete offline link graph, article fidelity and image limits."""
import sys
from pathlib import Path
from urllib.parse import urlsplit
from collections import Counter
from PIL import Image
from catalog import PROFILES, collect, parse, public_root

def require(ok, detail):
    if not ok:
        raise ValueError(detail)

def check(root, source=None):
    root = Path(root).resolve()
    posts = collect(public_root(source)) if source else {}
    todo, seen, external, maxload = [root/'index.html'], set(), set(), {}
    require((root/'extras.js').read_bytes()==Path(__file__).with_name('extras.js').read_bytes(), 'Unexpected script')
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        d = parse(f)
        size = f.stat().st_size
        require(not d.xpath('//iframe|//object|//embed|//link|//base|//form|//meta[@http-equiv="refresh"]'), f)
        for e in d.iter():
            require(all(not k.lower().startswith('on') for k in e.attrib), f)
        for e in d.xpath('//script'):
            require(not e.text and (f.parent/e.get('src','')).resolve()==root/'extras.js',f)
        for e in d.xpath('//a|//img|//script'):
            s = e.get('href' if e.tag=='a' else 'src')
            require(s,(f,e.tag))
            u = urlsplit(s)
            if u.scheme:
                require(e.tag=='a' and (u.scheme=='mailto' or u.scheme=='https' and u.hostname), (f,s))
                external.add(s)
                continue
            require(not u.netloc and not u.path.startswith('/') and '\\' not in s,s)
            target = (f.parent/u.path).resolve() if u.path else f
            require(target.is_relative_to(root) and target.is_file(), (f,s))
            if u.fragment:
                require(parse(target).xpath('//*[@id=$v]',v=u.fragment),(f,s))
            if e.tag=='a':
                require(target.suffix=='.html',(f,s))
                todo.append(target)
            elif e.tag=='img':
                device = target.relative_to(root).parts[0]
                w,h = PROFILES[device]
                with Image.open(target) as im:
                    require(im.width==w and 0<im.height<=h,target)
                    im.load()
                    require(im.convert('L').getextrema()[0]!=im.convert('L').getextrema()[1],f'Blank tile: {target}')
                size += target.stat().st_size
                if e.get('id')=='banner':
                    require(target.with_name('banner-en.jpg').is_file(),f)
            else:
                size += target.stat().st_size
        dev = f.relative_to(root).parts[0]
        maxload[dev] = max(size,maxload.get(dev,0))
    require(seen==set(root.rglob('*.html')), set(root.rglob('*.html'))-seen)
    for dev in PROFILES:
        day = root/dev
        night = day/'night'
        require({f.name for f in day.glob('*.html')}=={f.name for f in night.glob('*.html')},dev)
        for folder in (day,night):
            if posts:
                cards = [href for f in folder.glob('index*.html') for href in parse(f).xpath('//a[img[contains(@src,"-card.jpg")]]/@href')]
                expected = Counter(p.slug+'.html' for p in posts.values())
                require(Counter(cards)==expected, (folder,'homepage coverage'))
                require(Counter(parse(folder/'archives.html').xpath('//a[@class="chip"]/@href'))==expected,(folder,'archives'))
                for post in posts.values():
                    original = post.doc.get_element_by_id('article-container')
                    for gutter in original.xpath('.//td[@class="gutter"]'):
                        gutter.drop_tree()
                    prose = parse(folder/post.text).get_element_by_id('prose')
                    require(len(prose.xpath('.//a[@class="media"]'))==len(original.xpath('.//img')),post.title)
                    for e in prose.xpath('.//a[@class="media"]'):
                        e.drop_tree()
                    for tag in ('p','h1','h2','h3','h4','strong','em','br','hr','pre'):
                        def values(node):
                            return [e.text_content() for e in node.iter(tag)]
                        require(values(original)==values(prose), (folder, post.title,tag))
            print(folder.relative_to(root),len(list(folder.glob('*.html'))),'pages,',len(posts),'posts checked')
    print('OK:',len(seen),'HTML,',len(external),'external links. Max bytes incl. initial images & JS:',maxload)

if __name__=='__main__':
    check(*sys.argv[1:])
