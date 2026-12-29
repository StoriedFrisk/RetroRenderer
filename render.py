"""Render small, script-free documents in an isolated Chromium tab."""
import base64
import math
import mimetypes
import os
import re
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import unquote, urlsplit
from playwright.sync_api import sync_playwright

@contextmanager
def session(width, height):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('RETRO_CHROMIUM') or None)
        try:
            tab = browser.new_page(viewport={'width': width, 'height': height},
                                   device_scale_factor=1, locale='zh-CN', service_workers='block')
            tab.route('**/*', lambda route: route.abort())
            client = tab.context.new_cdp_session(tab)
            yield lambda method, **kw: client.send(method, kw)
        finally:
            browser.close()

theme="""
#body-wrap{min-height:0!important}
#post-info .meta-secondline{display:block!important}#post-info .meta-secondline>.post-meta-separator:first-child{display:none!important}
@media(max-width:400px){#post-info .post-meta-date-created ~ *,#post-info .post-meta-categories{display:none!important}}
*,*:before,*:after{animation:none!important;transition:none!important}
html,body{margin:0!important;padding:0!important;overflow:hidden!important;background:#f5f8fa!important}
body,#site-title,#site-subtitle,.post-title{font-family:"Noto Sans CJK SC","Microsoft YaHei",sans-serif!important}
#nav,#scroll-down,#site_social_icons,.post-meta-pv-cv,.article-meta-wrap .article-meta,
#post-info .post-meta-pv-cv,.headerlink,i{display:none!important}
#page-header{background-attachment:scroll!important}
#page-header.post-bg{height:238px!important}
#page-header.not-home-page{height:174px!important}
#page-header #page-site-info{top:50%!important;transform:translateY(-50%)!important}
#page-header #site-info{top:42%!important}
#site-subtitle{font-size:16px!important}
#page-header #post-info{bottom:22px!important}
#post-info .post-title{font-size:25px!important}
#content-inner{margin:0!important;padding:12px 10px!important;width:100%!important;max-width:none!important}
#content-inner>div{width:100%!important}
#post{padding:12px 18px!important}
#article-container{font-size:16px!important;line-height:1.95!important}
#article-container h1:before,#article-container hr:before{content:none!important}
#article-container h1{padding:0!important}
#article-container hr{margin:20px auto!important}
#recent-posts .recent-post-item{margin:0!important}
#recent-posts .post-bg{opacity:1!important}
#recent-posts .article-meta-wrap{display:block!important}
#recent-posts .article-meta-wrap:after{content:attr(data-target);color:#287496;margin-left:10px}
#recent-posts .post-meta-date{display:inline!important}
#recent-posts .post-meta-date:after{content:none!important}
#recent-posts .article-meta-separator{display:none!important}
@media(min-width:700px){#post{padding:20px 38px!important}#article-container{font-size:17px!important}}
"""
theme += """
#page-header.full_page{height:260px!important}
#page-header #site-info{top:34%!important}
#article-container{word-break:break-word!important;overflow-wrap:anywhere}
#article-container :is(h1,h2,h3,h4,h5,h6){padding-left:0!important}
#article-container h2:before,#article-container h3:before,#article-container h4:before{content:none!important}
#article-container pre{white-space:pre-wrap!important;word-break:break-all!important}
#article-container .media{color:#27729d;font-size:14px}
#article-container img{max-width:100%!important;max-height:320px!important;object-fit:contain}
html[data-theme=dark],html[data-theme=dark] body{background:#101822!important}
html[data-theme=dark] #post,html[data-theme=dark] .recent-post-item{background:#1b2734!important}
html[data-theme=dark] #article-container,html[data-theme=dark] .article-title{color:#d4e2eb!important}
html[data-theme=dark] #article-container .media,html[data-theme=dark] .article-meta-wrap:after{color:#94d4f2!important}
"""
class Renderer:
    def __init__(self, cdp, root, assets, width, height):
        self.cdp, self.root, self.assets = cdp, root, assets
        self.width, self.height = width, height
        self.css = (root/'css/index.css').read_text(encoding='utf-8') + theme
        self.cdp('Emulation.setDeviceMetricsOverride', width=width, height=height,
                 deviceScaleFactor=1, mobile=False)

    def file(self, url):
        u = urlsplit(url)
        if u.netloc or u.scheme:
            return None
        rel = unquote(u.path).lstrip('/')
        base = self.assets if rel.startswith('extra/') else self.root
        f = (base / rel.removeprefix('extra/')).resolve()
        if (f.is_relative_to(base) and f.is_file() and
                f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.gif', '.webp')):
            return f

    def data(self, url):
        f = self.file(url)
        if not f:
            raise ValueError('Missing local image: ' + url)
        return 'data:' + mimetypes.guess_type(f.name)[0] + ';base64,' + base64.b64encode(f.read_bytes()).decode()

    def evaluate(self, js):
        res = self.cdp('Runtime.evaluate', expression=js, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in res:
            raise RuntimeError(res['exceptionDetails'])
        return res['result'].get('value')

    def render(self, body, dark=False):
        body = re.sub(r'(?<=src=")(/[^"]+)', lambda m: self.data(m[1]), body)
        body = re.sub(r"url\('?(/[^')]+)'?\)", lambda m: "url('" + self.data(m[1]) + "')", body)
        mode = 'dark' if dark else 'light'
        content = f"""<!doctype html><html lang="zh-CN" data-theme="{mode}"><head><meta charset="utf-8">
        <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';img-src data:">
        <style>{self.css}</style></head><body><div id="body-wrap">{body}</div></body></html>"""
        frame = self.cdp('Page.getFrameTree')['frameTree']['frame']['id']
        self.cdp('Page.setDocumentContent',frameId=frame,html=content)
        ok = self.evaluate("""(async()=>{await document.fonts.ready;
          await Promise.all([...document.images].map(i=>i.decode()));
          for(const e of document.querySelectorAll('header')){
            let v=getComputedStyle(e).backgroundImage;
            if(v.startsWith('url(')){let i=new Image();i.src=v.slice(5,-2);await i.decode()}}
          return !!getComputedStyle(document.body).getPropertyValue('--font-color')})()""")
        if not ok:
            raise RuntimeError('Missing Butterfly theme variables')

    def shot(self, path, y, h):
        if not 0 < h <= self.height:
            raise ValueError((path, h))
        self.evaluate(f"document.getElementById('body-wrap').style.transform='translateY(-{y}px)'")
        self.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))")
        fmt = 'jpeg' if path.suffix == '.jpg' else 'png'
        result = self.cdp('Page.captureScreenshot', format=fmt,
                          clip=dict(x=0, y=0, width=self.width, height=h, scale=1),
                          **({'quality': 85} if fmt=='jpeg' else {}))
        path.write_bytes(base64.b64decode(result['data']))

    def block(self, path, body, dark=False):
        self.render(body, dark)
        h = math.ceil(self.evaluate("document.querySelector('#body-wrap').getBoundingClientRect().height"))
        self.shot(path, 0, h)

    def cuts(self):
        end, blocks, lines, overflow = self.evaluate("""(()=>{
          let a=document.querySelector('article'), r=document.createRange();
          let lines=[], walker=document.createTreeWalker(a,NodeFilter.SHOW_TEXT),node;
          while(node=walker.nextNode()){
            r.selectNodeContents(node);
            for(let b of r.getClientRects())if(b.height&&b.width) lines.push([b.top,b.bottom]);
          }
          for(let i of a.querySelectorAll('img,hr')){
            let b=i.getBoundingClientRect();lines.push([b.top,b.bottom]);
          }
          return [Math.ceil(document.querySelector('main').getBoundingClientRect().bottom),
          [...a.children].map(e=>{let b=e.getBoundingClientRect();return [b.top,b.bottom,e.tagName]}),
          lines,a.scrollWidth-a.clientWidth]})()""")
        if overflow > 1:
            raise ValueError('Article overflows by %d px' % overflow)
        return split_lines(end, blocks, lines, self.height)

def split_lines(end, blocks, lines, height):
    gaps = [round((a[1]+b[0])/2) for a,b in zip(blocks, blocks[1:]) if not re.match('H[1-6]$', a[2])]
    cuts = [0]
    while end - cuts[-1] > height:
        top = cuts[-1]
        limit = top + height
        near = [(t,b) for t,b in lines if b >= top and t <= limit + 1]
        def safe(v):
            return all(v <= t-1 or v >= b+1 for t,b in near)
        choices = [v for v in gaps if top + height*.52 < v <= limit and safe(v)]
        v = max(choices) if choices else next((v for v in range(limit, top, -1) if safe(v)), None)
        if v is None:
            raise ValueError('No safe break below ' + str(top))
        cuts.append(v)
    return cuts + [end]
