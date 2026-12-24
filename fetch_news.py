#!/usr/bin/env python3
"""Free cloud news fetcher for QUANT QUEST 90.
Python 3 stdlib only (no pip install, no API keys, no fake headlines).
Pulls all 12 Google News RSS categories + RBI Official Press Releases RSS into news.json.
"""
import json, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

IST = timezone(timedelta(hours=5, minutes=30))
HEADERS = {'User-Agent': 'QuantQuest90-Reader/2.0 (+https://github.com)'}

FEEDS = [
    ('economics', 'global economy OR inflation OR GDP OR central bank OR interest rates'),
    ('geopolitics', 'world news OR geopolitics OR diplomacy OR international relations'),
    ('india', 'India news OR RBI OR Indian economy OR Union Budget OR SEBI'),
    ('maharashtra', 'Maharashtra news OR Mumbai OR Pune OR Maharashtra government'),
    ('nagpur', 'Nagpur news OR Vidarbha OR Nagpur development'),
    ('ai', 'artificial intelligence OR generative AI OR AI model OR robotics'),
    ('tech', 'technology OR semiconductor OR quantum computing OR cloud computing'),
    ('science', 'science discovery OR space exploration OR ISRO OR NASA OR research'),
    ('business', 'business news India OR startups OR earnings OR manufacturing'),
    ('markets', 'NIFTY OR Sensex OR stock market India OR S&P 500 OR bond yields'),
    ('careers', 'education India OR ICAI OR scholarships OR finance careers OR jobs'),
    ('climate', 'climate change OR renewable energy India OR solar energy OR sustainability'),
]

def fetch_text(url, timeout=16):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', errors='replace')

def clean_url(u):
    return re.sub(r'[?&](utm_[^&]+|fbclid=[^&]+|gclid=[^&]+|oc=[^&]+)', '', u).rstrip('?&')

def parse_rss(xml_str, cat_id, fallback_source, limit=8):
    root = ET.fromstring(xml_str)
    out = []
    for item in root.findall('.//item')[:limit]:
        raw_title = (item.findtext('title') or '').strip()
        link = (item.findtext('link') or '').strip()
        if not raw_title or not link.startswith(('http://', 'https://')):
            continue
        src_el = item.find('source')
        source = (src_el.text.strip() if src_el is not None and src_el.text else fallback_source)
        title = raw_title
        if source and title.endswith(' - ' + source):
            title = title[:-(len(source) + 3)].strip()
        pub_raw = (item.findtext('pubDate') or '').strip()
        pub_ts = 0
        date_label = 'Date unavailable'
        if pub_raw:
            try:
                dt = parsedate_to_datetime(pub_raw)
                pub_ts = int(dt.timestamp() * 1000)
                date_label = dt.astimezone(IST).strftime('%d %b %Y, %I:%M %p')
            except Exception:
                pass
        out.append({
            'id': f'rss_{abs(hash(cat_id + "|" + link)) % 10**9}',
            'title': title,
            'source': source,
            'url': clean_url(link),
            'pubTs': pub_ts,
            'dateLabel': date_label,
            'description': '',
            'topic': cat_id,
            'importance': 'Important' if re.search(r'rbi|fed|inflation|gdp|budget|sebi|nagpur|maharashtra', title, re.I) else 'General update',
            'type': 'News'
        })
    return out

def main():
    articles = []
    rbi_items = []
    feed_status = {}
    for cat_id, q in FEEDS:
        url = 'https://news.google.com/rss/search?q=' + urllib.parse.quote(q) + '&hl=en-IN&gl=IN&ceid=IN:en'
        try:
            items = parse_rss(fetch_text(url), cat_id, 'Google News', limit=8)
            articles.extend(items)
            feed_status[cat_id] = {'status': 'ok' if items else 'empty', 'count': len(items), 'via': 'github-actions', 'error': ''}
        except Exception as e:
            feed_status[cat_id] = {'status': 'error', 'count': 0, 'via': 'github-actions', 'error': str(e)[:120]}

    try:
        rbi_items = parse_rss(fetch_text('https://rbi.org.in/pressreleases_rss.xml'), 'india', 'rbi.org.in (Official)', limit=8)
        for it in rbi_items:
            it['type'] = 'Official Release'
            it['importance'] = 'Important'
        feed_status['rbi'] = {'status': 'ok' if rbi_items else 'empty', 'count': len(rbi_items), 'via': 'github-actions', 'error': ''}
    except Exception as e:
        feed_status['rbi'] = {'status': 'error', 'count': 0, 'via': 'github-actions', 'error': str(e)[:120]}

    seen = set()
    deduped = []
    for a in sorted(articles, key=lambda x: x.get('pubTs', 0), reverse=True):
        dk = re.sub(r'[^a-z0-9]', '', a['title'].lower())[:68]
        if dk in seen or a['url'] in seen:
            continue
        seen.add(dk); seen.add(a['url'])
        deduped.append(a)

    now_ist = datetime.now(IST)
    with open('news.json', 'w', encoding='utf-8') as f:
        json.dump({
            'updatedAt': datetime.now(timezone.utc).isoformat(),
            'updatedAtIST': now_ist.strftime('%d %b %Y, %I:%M %p IST'),
            'feedStatus': feed_status,
            'articles': deduped[:120],
            'rbiItems': rbi_items
        }, f, indent=2, ensure_ascii=False)
    print('Updated news.json:', len(deduped), 'articles,', len(rbi_items), 'RBI items')

if __name__ == '__main__':
    main()
