"""Read only the public pages that the blog actually lists."""
import hashlib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit, unquote
from lxml import html

ROOT = 'https://storiedfrisk.github.io/'
STORY = '2026/10/12/SomeThingsAboutUs'
PROFILES = {'3ds': (320, 480), 'wiiu': (854, 448)}

def public_root(path):
    path = Path(path).resolve()
    if (path / 'public/index.html').is_file():
        path /= 'public'
    if not (path / 'css/index.css').is_file():
        raise ValueError('Expected generated Hexo pages and css/index.css at ' + str(path))
    return path

def parse(f):
    return html.fromstring(f.read_text(encoding='utf-8'))

def read(root, path):
    f = (root / path / 'index.html').resolve()
    if not f.is_relative_to(root):
        raise ValueError(path)
    return parse(f)

def key(value):
    return hashlib.sha256(value.encode()).hexdigest()[:12]

def permalink(url):
    u = urlsplit(urljoin(ROOT, url))
    if u.hostname != urlsplit(ROOT).hostname:
        return None
    path = unquote(u.path).strip('/').removesuffix('/index.html')
    if '..' in path.split('/') or '\\' in path:
        raise ValueError(path)
    return path

def absolute(url, path=''):
    u = urljoin(ROOT + path + '/', url.strip())
    return u if urlsplit(u).scheme == 'https' and urlsplit(u).hostname else None

@dataclass
class Post:
    path: str
    card: object
    doc: object
    title: str
    date: str
    categories: list
    tags: list

    @property
    def slug(self):
        return 'story' if self.path == STORY else 'p-' + key(self.path)
    @property
    def text(self):
        return 'text.html' if self.path == STORY else self.slug + '-text.html'

def collect(root):
    posts = {}
    paths = [root / 'index.html'] + sorted(
        (p for p in root.glob('page/*/index.html') if p.parent.name.isdigit()),
        key=lambda p: int(p.parent.name))
    for f in paths:
        cards = parse(f).xpath('//*[@id="recent-posts"]/div[contains(@class,"recent-post-item")]')
        if not cards:
            raise ValueError('No Butterfly cards in ' + str(f))
        for card in cards:
            path = permalink(card.xpath('.//a[contains(@class,"article-title")]/@href')[0])
            if not path or path in posts:
                continue
            doc = read(root, path)
            doc.get_element_by_id('article-container')
            def labels(cls):
                return list(dict.fromkeys(a.text_content().strip() for a in
                    doc.xpath('//a[@class=$cls]', cls=cls)))
            posts[path] = Post(path, card, doc,
                doc.xpath('//h1[@class="post-title"]')[0].text_content().strip(),
                doc.xpath('//time[@class="post-meta-date-created"]')[0].text_content().strip(),
                labels('post-meta-categories'), labels('post-meta__tags'))
    # Do not publish unlisted documents. Detect missing pagination using public archives.
    listed = {permalink(u) for f in [root/'archives/index.html', *root.glob('archives/page/*/index.html')]
              for u in parse(f).xpath('//a[contains(@class,"article-sort-item-title")]/@href')}
    if not posts or listed - set(posts):
        raise ValueError(f'Incomplete homepage pagination: {listed - set(posts)}')
    return posts
