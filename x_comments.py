"""Collect the replies that people send to brand accounts on X, as a CSV file.

Usage: python x_comments.py --total 1000 HokBen KFCINDONESIA

It reads X's own search page with the login in cookies/x_cookies.json, about 20 replies per page, and
waits between pages. It saves after every page: run the same command again to continue where it stopped.
"""
import argparse
import csv
import html
import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

COLUMNS = ['post_url', 'post_user', 'comment_user', 'comment_id', 'comment', 'comment_date']
OUTPUT = Path('result/csv/x_comments.csv')
JAKARTA = timezone(timedelta(hours=7))
PAUSE = (20, 35)  # seconds between two pages


def tweet_in(entry):
    """Returns the post held in a search entry, or an empty dict. X wraps posts with limited visibility."""
    result = entry.get('content', {}).get('itemContent', {}).get('tweet_results', {}).get('result', {})
    return result.get('tweet', result)


def text_of(tweet):
    """Returns the full text of a post. X cuts `full_text` at 280 characters and keeps the rest in a note."""
    note = (tweet.get('note_tweet') or {}).get('note_tweet_results', {}).get('result', {})
    return html.unescape(note.get('text') or tweet['details']['full_text'])


def reply_in(entry):
    """Returns the reply held in a search entry, or None for ads, cursors and posts that are not replies."""
    tweet = tweet_in(entry)
    return tweet if (tweet.get('reply_to_results') or {}).get('rest_id') else None


def comment_row(entry):
    """Returns the CSV row for a search entry, or None unless someone else replies to an existing account."""
    tweet = reply_in(entry)
    if not tweet:
        return None
    replied_to = (tweet.get('reply_to_user_results') or {}).get('result') or {}
    post_user = replied_to.get('core', {}).get('screen_name')
    comment_user = tweet['core']['user_results']['result']['core']['screen_name']
    if not post_user or post_user.lower() == comment_user.lower():
        return None
    written = datetime.fromtimestamp(tweet['details']['created_at_ms'] / 1000, JAKARTA)
    return {
        'post_url': f"https://x.com/{post_user}/status/{tweet['reply_to_results']['rest_id']}",
        'post_user': post_user,
        'comment_user': comment_user,
        'comment_id': tweet['rest_id'],
        'comment': text_of(tweet),
        'comment_date': written.strftime('%Y-%m-%d %H:%M:%S'),
    }


def search_x(query, before):
    """Returns one page of the newest posts that match a query, older than the post with id `before`."""
    import scraper
    from helpers.load_config import load_config

    config = load_config('platform/x.yaml')['x']
    cookies = load_config('cookies/x_cookies.json')
    if 'FIND THIS ITEM IN COOKIES' in cookies.values():
        raise SystemExit('Fill in auth_token and ct0 in cookies/x_cookies.json first.')
    query += f' max_id:{before - 1}' if before else ''
    session = scraper.create_scraper(config['library'], config.get('library_settings'), cookies)
    return scraper.generate_request(session, 'GET', f'https://x.com/search?q={quote(query)}&src=typed_query&f=live',
                                    cookies=cookies, result_transform='x_transform', timeout=20)


def search_replies(handle, before):
    return search_x(f'to:{handle} -from:{handle} filter:replies', before)


def pause_between_pages():
    time.sleep(random.uniform(*PAUSE))


def read_rows(path):
    if not path.exists():
        return []
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))


def collect(handles, total, path, search=search_replies, pause=pause_between_pages):
    """Adds replies to the CSV, one page per account in turn, until it holds `total` rows or none are left."""
    rows = read_rows(path)
    seen = {row['comment_id'] for row in rows}
    oldest = {}
    for row in rows:
        handle = row['post_user'].lower()
        oldest[handle] = min(oldest.get(handle, int(row['comment_id'])), int(row['comment_id']))
    active, first = list(handles), True
    while active and len(seen) < total:
        for handle in list(active):
            if len(seen) >= total:
                break
            if not first:
                pause()
            first = False
            entries = search(handle, oldest.get(handle.lower()))
            ids = [int(tweet['rest_id']) for tweet in map(reply_in, entries) if tweet]
            if not ids or min(ids) >= oldest.get(handle.lower(), float('inf')):
                active.remove(handle)
                continue
            oldest[handle.lower()] = min(ids)
            found = [row for row in map(comment_row, entries) if row]
            new = [row for row in found if row['comment_id'] not in seen][:total - len(seen)]
            if not new:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            is_new_file = not path.exists()
            with path.open('a', encoding='utf-8-sig' if is_new_file else 'utf-8', newline='') as file:
                writer = csv.DictWriter(file, COLUMNS)
                if is_new_file:
                    writer.writeheader()
                writer.writerows(new)
            seen.update(row['comment_id'] for row in new)
            print(f"{handle}: +{len(new)} (total {len(seen)}, back to {new[-1]['comment_date']})", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('handles', nargs='+', help='accounts without @, for example HokBen')
    parser.add_argument('--total', type=int, default=1000)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    collect(args.handles, args.total, args.output)
    print(f'Saved {len(read_rows(args.output))} rows in {args.output}')


if __name__ == '__main__':
    main()
