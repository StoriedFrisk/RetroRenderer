"""Post-process the validated 0.2 tree for Old 3DS. No changes to Wii U."""
from base64 import b64encode, b64decode
from io import BytesIO
from pathlib import Path
from hashlib import sha256
from copy import deepcopy
from PIL import Image
from lxml import html
import sys

PREFIX = 'data:image/jpeg;base64,'
LIMIT = 23000
DOCTYPE = '<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01 Transitional//EN" "http://www.w3.org/TR/html4/loose.dtd">'

def load(path):
    return html.fromstring(path.read_text(encoding='utf-8'))

def save(path, doc):
    content=html.tostring(doc,encoding='unicode')
    if 'charset=' not in content.split('</head>')[0].lower():
        content=content.replace('<head>','<head><meta http-equiv="Content-Type" content="text/html; charset=UTF-8">',1)
    path.write_text(DOCTYPE+content,encoding='utf-8')

def pieces(im):
    """Bound decoded dimensions and encoded URL length independently."""
    w,h=im.size
    if h<=240:
        for quality in (91,86,81,76):
            buf=BytesIO()
            im.save(buf,'JPEG',quality=quality,progressive=False,optimize=False,subsampling=2)
            if buf.tell()<=LIMIT:
                yield buf.getvalue(),h
                return
    mid=h//2
    if not mid:
        raise ValueError('Cannot fit a scanline')
    yield from pieces(im.crop((0,0,w,mid)))
    yield from pieces(im.crop((0,mid,w,h)))

def tag(data,h,label,src=None):
    return html.Element('img',src=src or PREFIX+b64encode(data).decode('ascii'),
                        width='320',height=str(h),alt=label,border='0')

def change(root):
    base=root/'3ds'
    pages=sorted(base.rglob('*.html'))
    if (base/'probe.html').exists():
        raise ValueError('Already converted, start with fresh 0.2 output')
    parts={}
    converted=set()
    for path in pages:
        doc=load(path)
        for img in doc.xpath('//img'):
            f=(path.parent/img.get('src')).resolve()
            if not f.is_relative_to(base.resolve()):
                raise ValueError(f)
            if f.name in ('guide.jpg','banner.jpg'):
                continue
            converted.add(path)
            if f in parts:
                continue
            parts[f]=[]
            with Image.open(f) as im:
                if im.width!=320:
                    raise ValueError(f)
                for data,h in pieces(im.convert('RGB')):
                    dest=f.parent/('r'+sha256(data).hexdigest()[:14]+'.jpg')
                    dest.write_bytes(data)
                    parts[f].append((data,h,dest))
                if sum(x[1] for x in parts[f])!=im.height:
                    raise ValueError(f)
    for path in sorted(converted):
        original=load(path)
        for embedded in (False,True):
            doc=deepcopy(original)
            dest=path if embedded else path.with_name('e'+path.name)
            switch='e'+path.name if embedded else path.name
            if not embedded:
                for a in doc.xpath('//a[@href]'):
                    href=a.get('href')
                    if ':' not in href and (path.parent/href).resolve() in converted:
                        a.set('href',href.rpartition('/')[0]+('/' if '/' in href else '')+'e'+Path(href).name)
            nav=doc.xpath('//div[@class="nav"]')[0]
            bar=html.Element('div',{'class':'bar'})
            bar.text='内嵌图' if embedded else '分图'
            a=html.Element('a',href=switch)
            a.text='换分图' if embedded else '换内嵌图'
            bar.append(a)
            a=html.Element('a',href=('../' if path.parent.name=='night' else '')+'probe.html')
            a.text='测图'
            bar.append(a)
            nav.addnext(bar)
            for img in doc.xpath('//img'):
                f=(path.parent/img.get('src')).resolve()
                if f not in parts:
                    continue
                parent=img.getparent()
                pos=parent.index(img)
                label=img.get('alt','')
                card=parent.tag=='a'
                if card:
                    parent.set('style','display:block')
                    cap=html.Element('div',{'class':'note'})
                    cap.text=label+' ›'
                    parent.append(cap)
                parent.remove(img)
                for i,(data,h,file) in enumerate(parts[f]):
                    url=None if embedded else ('../' if file.parent!=path.parent else '')+file.name
                    node=tag(data,h,label if i==0 else '',url)
                    node.set('class','rr')
                    parent.insert(pos+i,node)
            save(dest,doc)
    # Compare identical bytes via a normal URL and an inline URL, without theme CSS.
    sample=next((p for p in parts if p.name=='story-0.png'),next(iter(parts)))
    data,h,file=parts[sample][0]
    (base/'sample.jpg').write_bytes(data)
    doc=html.fromstring('<html><head><meta charset="utf-8"><meta name="viewport" content="width=320"><title>3DS 0.2.1</title><style>img{max-width:100%;height:auto}</style></head><body style="margin:0"></body></html>')
    body=doc.find('body')
    for label,url in [('A 外部 JPEG','sample.jpg'),('B 内嵌 JPEG',None)]:
        p=html.Element('p')
        p.text=label
        body.append(p)
        body.append(tag(data,h,label,url))
    for title,url in [('C 单独打开图片','sample.jpg'),('返回首页','index.html')]:
        a=html.Element('a',href=url)
        a.text=title
        body.append(a)
        body.append(html.Element('br'))
    save(base/'probe.html',doc)
    for f in parts:
        f.unlink()
    verify(root)

def verify(root):
    base=root/'3ds'
    todo=[base/'index.html']
    seen=set()
    n=0
    while todo:
        f=todo.pop()
        if f in seen:
            continue
        seen.add(f)
        d=load(f)
        for url in d.xpath('//a/@href|//script/@src|//img/@src'):
            if url.startswith(('https://','mailto:','#')):
                continue
            if url.startswith(PREFIX):
                if len(url)>32767:
                    raise ValueError('Oversized inline image')
                continue
            dest=(f.parent/url).resolve()
            if not dest.is_relative_to(root) or not dest.is_file():
                raise ValueError((f,url[:80]))
            if dest.is_relative_to(base) and dest.suffix=='.html':
                todo.append(dest)
        imgs=d.xpath('//img[@class="rr"]')
        if not imgs or f.name.startswith('e'):
            continue
        other=load(f.with_name('e'+f.name)).xpath('//img[@class="rr"]')
        if len(imgs)!=len(other):
            raise ValueError(f)
        for a,b in zip(imgs,other):
            data=b64decode(a.get('src').removeprefix(PREFIX),validate=True)
            if data!=(f.parent/b.get('src')).read_bytes() or len(data)>LIMIT:
                raise ValueError(f)
            with Image.open(BytesIO(data)) as im:
                im.load()
                if im.format!='JPEG' or im.info.get('progressive') or im.size!=(320,int(a.get('height'))) or im.height>240:
                    raise ValueError(f)
            n+=1
    if seen!=set(base.rglob('*.html')):
        raise ValueError(set(base.rglob('*.html'))-seen)
    print('3DS verified:',len(seen),'pages,',n,'matching image pairs')

if __name__=='__main__':
    change(Path(sys.argv[1]).resolve())
