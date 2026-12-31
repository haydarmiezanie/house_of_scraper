"""Collect YouTube video titles about brands and fill the "Templat postingan" sheet of a requirements workbook.

Usage: python youtube_titles.py "Kebutuhan data uji.xlsx" --plan searches/tahap2.yaml

It uses the official YouTube Data API with the key in headers/youtube_headers.json, one search per brand and
issue word. Google allows about 100 searches a day for free.
"""
import argparse
import re
from datetime import datetime
from itertools import zip_longest
from pathlib import Path

import yaml

import scraper
from helpers.load_config import load_config
from x_comments import JAKARTA
from x_posts import fill_template

OUTPUT = Path('result/youtube_titles.xlsx')
OFFICIAL_CHANNELS = {'kfc indonesia', 'hokben', 'mcdonalds indonesia', 'richeese factory', 'nabati indonesia',
                     'pizza hut indonesia'}


def plain(text):
    return ' '.join(re.sub("['\u2019]", '', text.lower()).split())


def call_api(module, params):
    """Returns the items of one YouTube Data API request."""
    config = load_config('platform/youtube.yaml')['youtube']
    headers = load_config('headers/youtube_headers.json')
    if 'FIND THIS ITEM IN HEADERS' in headers.values():
        raise SystemExit('Fill in the API key in headers/youtube_headers.json first.')
    return scraper.generate_request(scraper.create_scraper(config['library']), 'GET', config[module]['url'], params=params,
                                    headers=headers, result_transform='youtube_transform', timeout=20)


def video_row(video, brand, names, words):
    """Returns the template row, or None when the title lacks the brand or an issue word, or the brand posted it."""
    snippet = video['snippet']
    title = plain(snippet['title'])
    found = [word for word in words if word in title]
    if not found or not any(name in title for name in names) or plain(snippet['channelTitle']) in OFFICIAL_CHANNELS:
        return None
    published = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00')).astimezone(JAKARTA)
    return {
        'Brand': brand,
        'Platform': 'YouTube',
        'Tanggal': published.strftime('%Y-%m-%d'),
        'Judul': snippet['title'],
        'Teks postingan': snippet['description'],
        'Link': f"https://www.youtube.com/watch?v={video['id']}",
        'Akun penulis': snippet['channelTitle'],
        'Kata kunci': f"{next(name for name in names if name in title)} {', '.join(found)}",
        'Kelompok': 'Isu',
    }


def collect_videos(plan, api=call_api):
    """Returns up to `total` rows, one per brand in turn, so that no brand crowds out the others."""
    per_brand = []
    for brand, query, names, since in plan['brands']:
        ids, rows = {}, []  # a dict keeps the order and drops videos that several searches find
        for word in plan['words']:
            for item in api('search', {'q': f'{query} {word}', 'publishedAfter': f'{since}T00:00:00Z'}):
                ids[item['id']['videoId']] = None
        ids = list(ids)
        for start in range(0, len(ids), 50):
            videos = api('videos', {'id': ','.join(ids[start:start + 50])})  # search results cut the description
            rows += filter(None, (video_row(video, brand, names, plan['words']) for video in videos))
        print(f'{brand}: {len(rows)} titles', flush=True)
        per_brand.append(rows)
    in_turn = [row for group in zip_longest(*per_brand) for row in group if row]
    return list({row['Link']: row for row in reversed(in_turn)}.values())[::-1][:plan['total']]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('workbook', type=Path)
    parser.add_argument('--plan', type=Path, required=True)
    args = parser.parse_args()
    rows = collect_videos(yaml.safe_load(args.plan.read_text(encoding='utf-8'))['youtube'])
    fill_template(args.workbook, rows, OUTPUT)
    print(f'Saved {len(rows)} titles in {OUTPUT}')


if __name__ == '__main__':
    main()
