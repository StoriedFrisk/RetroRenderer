import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from lxml import html
from build import clean, numbered, shell
from catalog import collect, permalink, public_root, Post, STORY
from render import split_lines

class Tests(unittest.TestCase):
    def test_old_bookmarks(self):
        p = Post(STORY, None, None, '散文', '', [], [])
        self.assertEqual('story2.html',numbered(p.slug,1))
        self.assertEqual('text.html',p.text)

    def test_unicode_path(self):
        self.assertEqual('2026/05/19/游城',permalink('/2026/05/19/%E6%B8%B8%E5%9F%8E/'))
        self.assertIsNone(permalink('https://example.com/foo'))
        with self.assertRaises(ValueError):
            permalink('/foo/%2e%2e/x')

    def test_markup(self):
        source = html.fromstring('<article><script>alert(3)</script><h2>标题</h2><p onclick="run()">文<em>字</em><br>1'
                                 '<a href="javascript:bad()">链接</a><img alt="图" src="https://example.org/p.jpg"></p></article>')
        doc,toc,images = clean(source,'article',{},'test',{})
        self.assertEqual(len(toc),1)
        self.assertEqual(len(images),1)
        self.assertFalse(doc.xpath('.//script|.//@onclick'))
        self.assertEqual(doc.xpath('.//a/@href'),['https://example.org/p.jpg'])
        self.assertEqual(doc.xpath('.//em/text()'),['字'])
        self.assertEqual(len(doc.xpath('.//br')),1)

    def test_pages(self):
        self.assertNotIn('<script',shell('兼容',320,'内容'))
        self.assertIn('night',shell('兼容',320,'内容',True))
        self.assertIn('&lt;',shell('<',320,'内容'))

    def test_slices(self):
        lines = [(i,i+19) for i in range(2,1790,28)]
        cuts = split_lines(1800,[],lines,448)
        self.assertEqual((cuts[0],cuts[-1]),(0,1800))
        self.assertTrue(all(0 < b-a <= 448 for a,b in zip(cuts,cuts[1:])))
        self.assertTrue(all(not t<c<b for t,b in lines for c in cuts))
        with self.assertRaises(ValueError):
            split_lines(500,[],[(0,500)],448)

    def test_pagination_and_missing_cards(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'public'
            def write(path, text):
                f=root/path
                f.parent.mkdir(parents=True,exist_ok=True)
                f.write_text(text,encoding='utf-8')
            write('css/index.css','')
            for i in ('a','b'):
                write(i+'/index.html','<h1 class="post-title">'+i+'</h1><time class="post-meta-date-created">2026</time><article id="article-container">ok</article>')
            card='<div id="recent-posts"><div class="recent-post-item"><a class="article-title" href="/{}/">x</a></div></div>'
            write('index.html',card.format('a'))
            write('archives/index.html','<a class="article-sort-item-title" href="/b/">B</a>')
            self.assertEqual(root,public_root(tmp))
            with self.assertRaises(ValueError):
                collect(root)
            write('page/2/index.html',card.format('b'))
            self.assertEqual(list(collect(root)),['a','b'])

if __name__=='__main__':
    unittest.main()
