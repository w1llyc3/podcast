"""Fetch public RSS with bounded retries and explicit access diagnostics."""
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import feedparser

class FeedAccessError(RuntimeError):
    pass

def safe_url(url):
    value = urlsplit(url)
    return f'{value.scheme}://{value.hostname}{value.path}'

def fetch_feed(url, attempts=3):
    for attempt in range(attempts):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'PodcastMonitor/0.3',
                         'Accept': 'application/rss+xml, application/atom+xml, application/xml, text/xml'}), timeout=30) as response:
                status = response.status
                final_url = safe_url(response.url)
                content_type = response.headers.get('Content-Type', '')
                body = response.read(5 * 1024 * 1024 + 1)
                if len(body) > 5 * 1024 * 1024:
                    raise FeedAccessError('RSS exceeds 5 MiB safety limit')
                if 'text/html' in content_type.lower() or body.lstrip().lower().startswith((b'<!doctype html', b'<html')):
                    raise FeedAccessError(f'RSS access blocked or HTML error page: HTTP {status}; '
                        f'Content-Type={content_type}; final={final_url}. '
                        'Keep existing queue; obtain an accessible publisher RSS or ask its administrator for access.')
                parsed = feedparser.parse(body)
                if not parsed.entries or not parsed.version or parsed.get('bozo'):
                    reason = type(parsed.get('bozo_exception')).__name__ if parsed.get('bozo') else 'empty/non-feed response'
                    raise FeedAccessError(f'Invalid RSS: HTTP {status}; final={final_url}; reason={reason}; queue unchanged')
                print(f'RSS fetched: HTTP {status}; entries={len(parsed.entries)}; source={final_url}')
                return parsed
        except HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504):
                raise FeedAccessError(f'RSS HTTP {exc.code}: {safe_url(url)}; queue unchanged') from exc
            error = f'HTTP {exc.code}'
        except (URLError, TimeoutError, OSError) as exc:
            error = type(exc).__name__
        if attempt + 1 < attempts:
            print(f'RSS temporary failure ({error}); retry {attempt+2}/{attempts}')
            time.sleep(2 ** attempt)
    raise FeedAccessError(f'RSS fetch failed after {attempts} attempts: {safe_url(url)}; {error}; queue unchanged')
