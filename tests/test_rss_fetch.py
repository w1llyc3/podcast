import sys,unittest,runpy,tempfile,os,json
from pathlib import Path
from unittest.mock import patch
from io import BytesIO
sys.path.insert(0,str(Path.cwd()/'scripts'))
import rss_fetch as f
class Response(BytesIO):
 status=200;url='https://fixture/error';headers={'Content-Type':'application/rss+xml'}
class Tests(unittest.TestCase):
 def test_html_redirect(self):
  response=Response(b'<!doctype html><html>403 forbidden</html>');response.headers={'Content-Type':'text/html'}
  with patch.object(f,'urlopen',return_value=response):
   with self.assertRaisesRegex(f.FeedAccessError,'HTML error page'):f.fetch_feed('https://fixture/rss')
 def test_retry(self):
  with patch.object(f,'urlopen',side_effect=[TimeoutError(),Response(b'<rss version="2.0"><channel><title>fixture</title><item><guid>one</guid></item></channel></rss>')]),patch.object(f.time,'sleep'):
   self.assertEqual(len(f.fetch_feed('https://fixture/rss').entries),1)
 def test_failure_preserves_baseline(self):
  script=Path.cwd()/'scripts/rss_watch.py';old=Path.cwd()
  with tempfile.TemporaryDirectory(dir=old) as tmp:
   try:
    os.chdir(tmp);Path('config').mkdir();Path('queue').mkdir();Path('config/feeds.json').write_text(json.dumps([{'id':'fixture','rss':'https://fixture','enabled':True}]))
    p=Path('queue/state.json');p.write_bytes(b'{"feeds":{"fixture":["old"]},"pending":[]}');before=p.read_bytes()
    with patch.object(f,'fetch_feed',side_effect=f.FeedAccessError('blocked')):
     with self.assertRaises(f.FeedAccessError):runpy.run_path(str(script))
    self.assertEqual(before,p.read_bytes())
   finally:os.chdir(old)
if __name__=='__main__':unittest.main(verbosity=2)
