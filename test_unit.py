"""Offline unit tests: no network access needed.

Run with: pytest test_unit.py -v
"""
import csv

import pytest

import scraper
from helpers.load_config import load_config


class _Response:
    def __init__(self, payload, status_code=200, headers=None):
        self._payload = payload
        self.status_code = status_code
        self.headers = headers or {}

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


class _RecordingScraper:
    """Stands in for a requests/cloudscraper session and records each call."""

    def __init__(self, payload=None):
        self.calls = []
        self._payload = payload if payload is not None else {"data": "ok"}

    def get(self, url, **kwargs):
        self.calls.append(("GET", url, kwargs))
        return _Response(self._payload)

    def post(self, url, **kwargs):
        self.calls.append(("POST", url, kwargs))
        return _Response(self._payload)


# --- loop mode -------------------------------------------------------------

def test_loop_mode_sends_headers_cookies_and_timeout_in_the_right_place():
    fake = _RecordingScraper()
    headers = {"Accept": "application/json"}
    cookies = {"session": "abc"}

    scraper.generate_request(
        fake, "GET", "https://example.test/{url_id}",
        headers=headers, cookies=cookies,
        loop_scraper=True, item_list=["a", "b"],
    )

    assert [c[1] for c in fake.calls] == ["https://example.test/a", "https://example.test/b"]
    for _, _, kwargs in fake.calls:
        assert kwargs["headers"] == headers
        assert kwargs["cookies"] == cookies
        assert kwargs["timeout"] == 10
        assert kwargs["params"] is None


def test_loop_mode_applies_result_transform():
    fake = _RecordingScraper(payload={"data": {"id": 1}})

    result = scraper.generate_request(
        fake, "GET", "https://example.test/{url_id}",
        result_transform="blibli_transform",
        loop_scraper=True, item_list=["a"],
    )

    assert result == [{"id": 1}]


def test_loop_mode_fills_additional_url_from_subitem_list():
    fake = _RecordingScraper()

    scraper.generate_request(
        fake, "GET", "https://example.test/{url_id}?pp={additional_url}",
        loop_scraper=True, item_list=["shop1"], subitem_list=["PP-1"],
    )

    assert fake.calls[0][1] == "https://example.test/shop1?pp=PP-1"


# --- errors are real exceptions ---------------------------------------------

def test_unsupported_request_type_raises_value_error():
    with pytest.raises(ValueError, match="GET"):
        scraper.generate_request(_RecordingScraper(), "PUT", "https://example.test")


def test_loop_mode_without_item_list_raises_value_error():
    with pytest.raises(ValueError, match="item_list"):
        scraper.generate_request(_RecordingScraper(), "GET", "https://example.test/{url_id}", loop_scraper=True)


def test_unknown_transform_module_raises_import_error():
    with pytest.raises(ImportError, match="transform"):
        scraper.generate_request(_RecordingScraper(), "GET", "https://example.test", result_transform="does_not_exist")


def test_unsupported_output_format_raises_value_error(tmp_path):
    with pytest.raises(ValueError, match="xml"):
        scraper.save_result([{"a": 1}], "m", "s", "xml", result_dir=str(tmp_path))


def test_load_config_with_unsupported_extension_raises_runtime_error(tmp_path):
    path = tmp_path / "config.txt"
    path.write_text("x")
    with pytest.raises(RuntimeError, match="Unsupported file format"):
        load_config(str(path))


def test_load_config_missing_file_raises_runtime_error(tmp_path):
    with pytest.raises(RuntimeError, match="Error loading config file"):
        load_config(str(tmp_path / "missing.yaml"))


def test_main_with_bad_module_format_raises_value_error():
    with pytest.raises(ValueError, match="main.sub"):
        scraper.main(["--module", "nodot"])


def test_main_with_unknown_sub_module_raises_value_error():
    with pytest.raises(ValueError, match="does not exist"):
        scraper.main(["--module", "idx.not_a_sub_module"])


def test_failed_request_raises_runtime_error():
    class _Failing(_RecordingScraper):
        def get(self, url, **kwargs):
            raise ConnectionError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        scraper.generate_request(_Failing(), "GET", "https://example.test")


# --- CSV output --------------------------------------------------------------

def _read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_csv_accepts_a_single_dict(tmp_path):
    path = scraper.save_result({"name": "Toko", "price": 100}, "m", "s", "csv", result_dir=str(tmp_path))

    assert _read_csv(path) == [{"name": "Toko", "price": "100"}]


def test_csv_keeps_column_order_and_unions_keys(tmp_path):
    rows = [{"b": 1, "a": 2}, {"a": 3, "c": 4}]
    path = scraper.save_result(rows, "m", "s", "csv", result_dir=str(tmp_path))

    with open(path, encoding="utf-8") as f:
        assert f.readline().strip() == "b,a,c"
    assert _read_csv(path)[1] == {"b": "", "a": "3", "c": "4"}


def test_csv_is_written_as_utf8(tmp_path):
    path = scraper.save_result([{"name": "Kopi Gayo ☕ – ñ"}], "m", "s", "csv", result_dir=str(tmp_path))

    assert _read_csv(path) == [{"name": "Kopi Gayo ☕ – ñ"}]


def test_csv_with_empty_list_raises_value_error(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        scraper.save_result([], "m", "s", "csv", result_dir=str(tmp_path))


# --- Facebook transform --------------------------------------------------------

class _TextResponse:
    def __init__(self, text):
        self.text = text


def test_facebook_transform_returns_one_dict_per_line():
    from transform_code.facebook_transform import transform

    result = transform(_TextResponse('{"data": {"a": 1}}\n{"label": "x", "data": {"b": 2}}'))

    assert result == [{"data": {"a": 1}}, {"label": "x", "data": {"b": 2}}]


def test_facebook_transform_raises_on_graphql_error_without_data():
    from transform_code.facebook_transform import transform

    body = '{"errors": [{"message": "Rate limit exceeded", "severity": "CRITICAL", "code": 1675004}], "extensions": {"is_final": true}}'
    with pytest.raises(ValueError, match="Rate limit exceeded.*1675004"):
        transform(_TextResponse(body))


def test_facebook_transform_keeps_partial_data_with_errors():
    from transform_code.facebook_transform import transform

    body = '{"data": {"a": 1}, "errors": [{"message": "minor", "code": 1}]}'

    assert transform(_TextResponse(body)) == [{"data": {"a": 1}, "errors": [{"message": "minor", "code": 1}]}]


def test_facebook_transform_ignores_blank_lines():
    from transform_code.facebook_transform import transform

    assert transform(_TextResponse('{"data": {"a": 1}}\n\n')) == [{"data": {"a": 1}}]


# --- Cloudflare challenge retry ------------------------------------------------

class _HTTPErrorResponse(_Response):
    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"{self.status_code} Client Error")


def _challenge():
    return _HTTPErrorResponse(None, status_code=403, headers={"cf-mitigated": "challenge"})


class _SequenceScraper:
    """Returns the given responses in order, one per request."""

    def __init__(self, *responses):
        self._responses = list(responses)
        self.calls = 0

    def get(self, url, **kwargs):
        self.calls += 1
        return self._responses.pop(0)

    post = get


@pytest.fixture
def sleeps(monkeypatch):
    waited = []
    monkeypatch.setattr("helpers.http_helpers.time.sleep", waited.append)
    return waited


def test_cloudflare_challenge_is_retried_until_success(sleeps):
    fake = _SequenceScraper(_challenge(), _challenge(), _HTTPErrorResponse({"data": "ok"}))

    result = scraper.generate_request(fake, "GET", "https://example.test")

    assert result == {"data": "ok"}
    assert fake.calls == 3
    assert len(sleeps) == 2


def test_cloudflare_challenge_gives_up_after_three_retries(sleeps):
    fake = _SequenceScraper(*[_challenge() for _ in range(4)])

    with pytest.raises(RuntimeError, match="403"):
        scraper.generate_request(fake, "GET", "https://example.test")

    assert fake.calls == 4
    assert len(sleeps) == 3


def test_post_requests_are_retried_on_challenge(sleeps):
    fake = _SequenceScraper(_challenge(), _HTTPErrorResponse({"data": "ok"}))

    assert scraper.generate_request(fake, "POST", "https://example.test") == {"data": "ok"}
    assert fake.calls == 2


def test_plain_403_is_not_retried(sleeps):
    fake = _SequenceScraper(_HTTPErrorResponse(None, status_code=403))

    with pytest.raises(RuntimeError, match="403"):
        scraper.generate_request(fake, "GET", "https://example.test")

    assert fake.calls == 1
    assert sleeps == []


# --- TikTok transform ----------------------------------------------------------

class _JSONTextResponse:
    """Behaves like requests: json() fails on an empty body."""

    def __init__(self, text):
        self.text = text

    def json(self):
        import json
        return json.loads(self.text)


def test_tiktok_transform_returns_item_list():
    from transform_code.tiktok_transform import transform

    assert transform(_JSONTextResponse('{"statusCode": 0, "itemList": [{"id": "1"}]}')) == [{"id": "1"}]


@pytest.mark.parametrize("body", ['{"statusCode": 100001}', '{"status_code": 100001}'])
def test_tiktok_transform_reports_status_code_when_item_list_is_missing(body):
    from transform_code.tiktok_transform import transform

    with pytest.raises(ValueError, match="100001"):
        transform(_JSONTextResponse(body))


def test_tiktok_transform_reports_empty_body():
    from transform_code.tiktok_transform import transform

    with pytest.raises(ValueError, match="empty response"):
        transform(_JSONTextResponse(""))


# --- Tokopedia product page ----------------------------------------------------

def _tokopedia_page(cache):
    import json
    return f"<html><script>window.__cache={json.dumps(cache)};\n</script><script>var a = 1;</script></html>"


# Apollo cache as Tokopedia embeds it: flat entries that point to each other by id.
_TOKOPEDIA_CACHE = {
    "ROOT_QUERY": {'pdpMainInfo({"productKey":"lego"})': {"type": "id", "id": "$main"}},
    "$main": {
        "data": {"type": "id", "id": "$main.data"},
        "components": [{"type": "id", "id": "$main.components.0"}],
        "__typename": "pdpMainInfo",
    },
    "$main.data": {"basicInfo": {"type": "id", "id": "basic1"}},
    "basic1": {"productID": "1", "shopName": "Toko", "__typename": "pdpBasicInfo"},
    "$main.components.0": {
        "name": "product_content",
        "type": "product_content",
        "data": [{"type": "id", "id": "$main.components.0.data.0"}],
    },
    "$main.components.0.data.0": {"price": 802000, "optionName": {"type": "json", "json": ["Biru"]}},
}


def test_tokopedia_transform_rebuilds_the_product():
    from transform_code.tokopedia_transform import transform

    assert transform(_TextResponse(_tokopedia_page(_TOKOPEDIA_CACHE))) == {
        "basicInfo": {"productID": "1", "shopName": "Toko"},
        "components": [{
            "name": "product_content",
            "type": "product_content",
            "data": [{"price": 802000, "optionName": ["Biru"]}],
        }],
    }


@pytest.mark.parametrize("page", [
    "<html>Website tokopedia memerlukan javascript</html>",
    _tokopedia_page({"ROOT_QUERY": {"isAuthenticatedV2": ""}}),
    _tokopedia_page({}),
])
def test_tokopedia_transform_rejects_a_page_without_product_data(page):
    from helpers.http_helpers import IncompletePageError
    from transform_code.tokopedia_transform import transform

    with pytest.raises(IncompletePageError, match="no product data"):
        transform(_TextResponse(page))


class _PageResponse(_HTTPErrorResponse):
    def __init__(self, text, status_code=200):
        super().__init__(None, status_code=status_code)
        self.text = text


def test_incomplete_page_is_retried_until_the_data_is_there(sleeps):
    fake = _SequenceScraper(_PageResponse("<html></html>"), _PageResponse(_tokopedia_page(_TOKOPEDIA_CACHE)))

    result = scraper.generate_request(fake, "GET", "https://example.test", result_transform="tokopedia_transform")

    assert result["basicInfo"]["productID"] == "1"
    assert fake.calls == 2
    assert len(sleeps) == 1


def test_incomplete_page_gives_up_after_three_retries(sleeps):
    fake = _SequenceScraper(*[_PageResponse("<html></html>") for _ in range(4)])

    with pytest.raises(RuntimeError, match="no product data"):
        scraper.generate_request(fake, "GET", "https://example.test", result_transform="tokopedia_transform")

    assert fake.calls == 4
    assert len(sleeps) == 3


def test_other_transform_errors_are_not_retried(sleeps):
    fake = _SequenceScraper(_PageResponse(""))

    with pytest.raises(RuntimeError, match="empty response"):
        scraper.generate_request(fake, "GET", "https://example.test", result_transform="tiktok_transform")

    assert fake.calls == 1
    assert sleeps == []


# --- X search page ---------------------------------------------------------------

_X_ENTRIES = [
    {"entry_id": "tweet-1", "content": {"text": 'Halo "dunia" <b> \\ \n baris dua'}},
    {"entry_id": "cursor-bottom-0", "content": {"value": "abc"}},
]


def _x_page(*instructions):
    """Builds a page the way X does: JSON inside a JavaScript string, with < written as \\x3C."""
    import json

    def js_string(value):
        return json.dumps(json.dumps(value, separators=(',', ':'))).replace("<", "\\x3C")

    viewer = {"data": {"viewer": {"user_results": {"result": {"rest_id": "999"}}}}}
    search = {"data": {"search_by_raw_query": {"search_timeline": {"timeline": {"instructions": list(instructions)}}}}}
    return f"<html><script>$R[1]={{value:{js_string(viewer)}}};$R[2]={{value:{js_string(search)}}}</script></html>"


class _XResponse(_PageResponse):
    def __init__(self, text, url="https://x.com/search?q=indonesia"):
        super().__init__(text)
        self.url = url


def test_x_transform_returns_the_search_entries():
    from transform_code.x_transform import transform

    page = _x_page({"__typename": "TimelineClearCache"}, {"__typename": "TimelineAddEntries", "entries": _X_ENTRIES})

    assert transform(_XResponse(page)) == _X_ENTRIES


def test_x_transform_returns_an_empty_list_when_nothing_matches():
    from transform_code.x_transform import transform

    assert transform(_XResponse(_x_page({"__typename": "TimelineClearCache"}))) == []


def test_x_transform_says_when_the_login_is_rejected():
    from helpers.http_helpers import IncompletePageError
    from transform_code.x_transform import transform

    response = _XResponse("<html></html>", url="https://x.com/i/jf/onboarding/web?mode=login")

    with pytest.raises(ValueError, match="cookies/x_cookies.json") as error:
        transform(response)
    assert not isinstance(error.value, IncompletePageError)  # logging in again is the only fix, not a retry


def test_x_transform_asks_for_a_retry_when_the_page_has_no_results_data():
    from helpers.http_helpers import IncompletePageError
    from transform_code.x_transform import transform

    with pytest.raises(IncompletePageError, match="no search data"):
        transform(_XResponse("<html></html>"))


def test_x_modules_each_search_their_own_tab():
    from urllib.parse import parse_qs, urlsplit

    config = load_config("platform/x.yaml")["x"]
    modules = ["top", "latest", "people", "media", "lists"]

    tabs = [parse_qs(urlsplit(config[m]["url"]).query)["f"][0] for m in modules]
    assert tabs == ["top", "live", "user", "media", "list"]
    assert all(config[m]["insert_cookies"] and "insert_headers" not in config[m] for m in modules)


# --- Skill script: find_page_data --------------------------------------------------

def _find_page_data():
    import importlib.util
    path = "skills/house-of-scraper/scripts/find_page_data.py"
    spec = importlib.util.spec_from_file_location("find_page_data", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_PRODUCT = {"product": {"name": "Lego <b>", "offers": [{"price": 802000}]}}


def _page_with(script, attributes=""):
    return f"<html><body><script{attributes}>{script}</script></body></html>"


def _embeddings():
    import json
    plain = json.dumps(_PRODUCT)
    return [
        _page_with(plain, ' type="application/ld+json"'),
        _page_with(f"var a = {{}}; window.__cache={plain};\nrun(1);"),
        _page_with(f"push({{value:{json.dumps(plain)}}})"),
        _page_with(f"push({{value:{json.dumps(plain)}}})".replace("<", "\\x3C")),
    ]


@pytest.mark.parametrize("page", _embeddings(), ids=["json script", "assignment", "js string", "js string with \\x3C"])
def test_find_page_data_finds_json_however_it_is_embedded(page):
    assert [data for _, data in _find_page_data().find_json(page, min_chars=20)] == [_PRODUCT]


def test_find_page_data_ignores_pages_without_json():
    assert _find_page_data().find_json(_page_with("var a = function() { return 1; }"), min_chars=20) == []


def test_find_page_data_lists_the_path_to_a_key():
    assert list(_find_page_data().find_key(_PRODUCT, "PRICE")) == [('["product"]["offers"][0]["price"]', 802000)]


def test_tokopedia_asks_for_the_desktop_page():
    # A random mobile browser gets a page without product data, on every retry too.
    browser = load_config("platform/tokopedia.yaml")["tokopedia"]["library_settings"]["browser"]

    assert browser["desktop"] is True
    assert browser["platform"] == "windows"


# --- Skill package -------------------------------------------------------------------

SKILL_TOOLKIT = "house-of-scraper/toolkit/"


@pytest.fixture(scope="module")
def skill_package():
    from build_skill import package_files
    return package_files()


def test_skill_package_holds_only_sites_that_need_no_login(skill_package):
    platforms = {name for name in skill_package if name.startswith(SKILL_TOOLKIT + "platform/")}

    assert platforms == {f"{SKILL_TOOLKIT}platform/{site}.yaml" for site in ("blibli", "glints")}
    assert {"house-of-scraper/SKILL.md", SKILL_TOOLKIT + "scraper.py", SKILL_TOOLKIT + "LICENSE"} <= set(skill_package)


def test_skill_package_has_no_cookies_or_challenge_handling(skill_package):
    toolkit = {name: data.lower() for name, data in skill_package.items() if name.startswith(SKILL_TOOLKIT)}

    for word in (b"cloudscraper", b"cookie", b"cf-mitigated", b"device_id", b"mozilla"):
        assert not [name for name, data in toolkit.items() if word in data], word


def test_skill_package_pins_every_dependency(skill_package):
    lines = skill_package[SKILL_TOOLKIT + "requirements.txt"].decode().splitlines()
    packages = [line for line in lines if line and not line.startswith("#")]

    assert packages and all("==" in line for line in packages)


def test_skill_package_does_not_download_the_toolkit(skill_package):
    instructions = b"".join(data for name, data in skill_package.items() if name.endswith(".md"))

    assert b"git clone" not in instructions
    assert b"github.com" not in instructions


# --- Skill toolkit: run as a user would, against a local site -------------------------

@pytest.fixture
def local_site():
    """A small site that records each request and answers from a {path: (status, body)} dict."""
    import json
    import threading
    import time
    from http.server import BaseHTTPRequestHandler, HTTPServer

    pages, requests_seen = {}, []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests_seen.append((time.monotonic(), self.path, self.headers.get("User-Agent")))
            status, body = pages.get(self.path, (404, {}))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", pages, requests_seen
    server.shutdown()
    server.server_close()


@pytest.fixture
def run_toolkit(tmp_path):
    """Runs a module of the skill's toolkit from a copy that also holds an "example" site."""
    import shutil
    import subprocess
    import sys

    toolkit = tmp_path / "toolkit"
    shutil.copytree("skills/house-of-scraper/toolkit", toolkit, ignore=shutil.ignore_patterns("result", "__pycache__"))

    def run(module, config, *args):
        (toolkit / "platform" / "example.yaml").write_text(config, encoding="utf-8")
        result = subprocess.run([sys.executable, str(toolkit / "scraper.py"), "--module", module, *args],
                                capture_output=True, text=True, encoding="utf-8", cwd=tmp_path)
        return result, toolkit / "result" / "json"

    return run


LOOP_CONFIG = """
example:
  {delay}
  category:
    url: '{site}/list'
    request_type: 'get'
  detail:
    url: '{site}/item/{{url_id}}'
    request_type: 'get'
    loop_scraper: True
    main_list: 'category'
    cleanup_list: '["products"][{{}}]["id"]'
"""


@pytest.mark.parametrize("delay", ["", "delay: 0"])
def test_toolkit_pauses_between_requests_even_when_told_not_to(local_site, run_toolkit, delay):
    import json
    site, pages, seen = local_site
    pages.update({"/list": (200, {"products": [{"id": 1}, {"id": 2}]}), "/item/1": (200, {"n": 1}), "/item/2": (200, {"n": 2})})
    config = LOOP_CONFIG.format(site=site, delay=delay)

    run_toolkit("example.category", config, "--output", "json")
    result, folder = run_toolkit("example.detail", config, "--output", "json")

    assert json.loads((folder / "example_detail.json").read_text(encoding="utf-8")) == [{"n": 1}, {"n": 2}], result.stderr
    assert [path for _, path, _ in seen] == ["/list", "/item/1", "/item/2"]
    assert seen[2][0] - seen[1][0] >= 3
    assert all(agent.startswith("HouseOfScraper/") for _, _, agent in seen)


@pytest.mark.parametrize("status", [403, 429])
def test_toolkit_stops_at_the_first_refusal(local_site, run_toolkit, status):
    site, pages, seen = local_site
    pages["/list"] = (status, {})

    result, folder = run_toolkit("example.category", LOOP_CONFIG.format(site=site, delay=""), "--output", "json")

    assert result.returncode != 0
    assert f"refused the request ({status})" in result.stderr
    assert "Traceback" not in result.stderr
    assert len(seen) == 1
    assert not folder.exists()


def test_toolkit_names_the_modules_it_has(run_toolkit):
    result, _ = run_toolkit("example.nothing", LOOP_CONFIG.format(site="", delay=""))

    assert result.returncode != 0
    assert "example.category, example.detail" in result.stderr


# --- Shopee ------------------------------------------------------------------------

@pytest.mark.parametrize("tag", [
    '<script type="text/mfe-initial-data" data-module="c2hvcA==">',
    "<script data-module='x' type='text/mfe-initial-data'>",
])
def test_shopee_transform_reads_the_page_data(tag):
    from transform_code.shopee_transform import transform

    page = f'<script type="text/other">{{"no": 1}}</script>{tag} {{"name": "A &amp; B <b>"}} </script>'

    assert transform(_TextResponse(page)) == {"name": "A &amp; B <b>"}


def test_shopee_transform_reports_a_page_without_data():
    from transform_code.shopee_transform import transform

    with pytest.raises(ValueError, match="No script tag found"):
        transform(_TextResponse("<html></html>"))


# --- X comments ----------------------------------------------------------------------

def _x_reply(comment_id, brand="BrandID", text="Enak &amp; murah", post_id="900"):
    """A search entry as X sends it: a reply by "budi" to a post of the brand."""
    return {"content": {"itemContent": {"tweet_results": {"rest_id": str(comment_id), "result": {
        "rest_id": str(comment_id),
        "core": {"user_results": {"result": {"core": {"screen_name": "budi"}}}},
        "details": {"full_text": text, "created_at_ms": 1767225600000},
        "reply_to_results": {"rest_id": post_id} if post_id else None,
        "reply_to_user_results": {"result": {"core": {"screen_name": brand}}},
    }}}}}


def test_x_comment_row_has_the_requested_columns():
    from x_comments import comment_row

    assert comment_row(_x_reply(1000)) == {
        "post_url": "https://x.com/BrandID/status/900",
        "post_user": "BrandID",
        "comment_user": "budi",
        "comment_id": "1000",
        "comment": "Enak & murah",
        "comment_date": "2026-01-01 07:00:00",
    }


def _x_reply_to_a_deleted_account():
    entry = _x_reply(1)
    entry["content"]["itemContent"]["tweet_results"]["result"]["reply_to_user_results"] = {"rest_id": "5", "result": {}}
    return entry


@pytest.mark.parametrize("entry", [_x_reply(1, post_id=None), _x_reply(1, brand="Budi"), _x_reply_to_a_deleted_account(), {"content": {"cursor_type": "Top"}}, {}])
def test_x_comment_row_skips_entries_that_are_not_replies(entry):
    from x_comments import comment_row

    assert comment_row(entry) is None


def _collect(tmp_path, pages, total=100, brands=("BrandID",)):
    """Runs collect against {handle: [page, ...]} and returns (rows in the CSV, searches made, pauses)."""
    import csv
    from x_comments import collect

    searches, pauses = [], []

    def search(handle, before):
        searches.append((handle, before))
        page = pages[handle].pop(0) if pages[handle] else []
        if isinstance(page, Exception):
            raise page
        return page

    path = tmp_path / "comments.csv"
    try:
        collect(brands, total, path, search=search, pause=lambda: pauses.append(1))
    finally:
        rows = list(csv.DictReader(path.open(encoding="utf-8-sig"))) if path.exists() else []
        _collect.last = rows, searches, pauses
    return _collect.last


def test_x_collect_pages_back_and_shares_the_total_between_brands(tmp_path):
    pages = {"A": [[_x_reply(30, "A"), _x_reply(20, "A")], [_x_reply(10, "A")]], "B": [[_x_reply(25, "B")]]}

    rows, searches, pauses = _collect(tmp_path, pages, brands=("A", "B"))

    assert [row["comment_id"] for row in rows] == ["30", "20", "25", "10"]
    assert searches == [("A", None), ("B", None), ("A", 20), ("B", 25), ("A", 10)]
    assert len(pauses) == len(searches) - 1


def test_x_collect_stops_at_the_total(tmp_path):
    rows, searches, _ = _collect(tmp_path, {"BrandID": [[_x_reply(3), _x_reply(2)], [_x_reply(1)]]}, total=2)

    assert len(rows) == 2 and len(searches) == 1


def test_x_collect_resumes_after_a_failure_without_duplicates(tmp_path):
    with pytest.raises(RuntimeError):
        _collect(tmp_path, {"BrandID": [[_x_reply(3), _x_reply(2)], RuntimeError("429")]})
    assert len(_collect.last[0]) == 2

    rows, searches, _ = _collect(tmp_path, {"BrandID": [[_x_reply(2), _x_reply(1)]]})

    assert [row["comment_id"] for row in rows] == ["3", "2", "1"]
    assert searches[0] == ("BrandID", 2)


def test_x_transform_reads_search_data_embedded_as_an_object():
    from transform_code.x_transform import transform

    page = ('<script>push({"result":{"kind":0,"value":{"data":{"search_by_raw_query":{"search_timeline":{"timeline":'
            '{"instructions":[{"__typename":"TimelineAddEntries","entries":[{"text":"a \\x3Cb> {c}"}]}]}}}}}}})</script>')
    response = _TextResponse(page)
    response.url = "https://x.com/search?q=a"

    assert transform(response) == [{"text": "a <b> {c}"}]


def test_x_collect_goes_on_after_a_page_without_usable_replies(tmp_path):
    own_replies = [_x_reply(9, brand="Budi"), _x_reply(8, brand="Budi")]

    rows, searches, _ = _collect(tmp_path, {"BrandID": [own_replies, [_x_reply(7)]]})

    assert [row["comment_id"] for row in rows] == ["7"]
    assert searches == [("BrandID", None), ("BrandID", 8), ("BrandID", 7)]


def test_x_comment_row_reads_a_reply_with_limited_visibility():
    from x_comments import comment_row

    entry = _x_reply(1000)
    results = entry["content"]["itemContent"]["tweet_results"]
    results["result"] = {"__typename": "TweetWithVisibilityResults", "tweet": results["result"]}

    assert comment_row(entry)["comment_id"] == "1000"


# --- X posts -------------------------------------------------------------------------

_X_QUERY = '(richeese OR "richeese factory") (kecewa OR "gak enak") lang:id -filter:replies since:2025-01-01'


def _x_post(post_id, text="Richeese gak enak &amp; bikin kecewa", user="budi", kind="tweet"):
    return {"entry_id": f"{kind}-{post_id}", "content": {"itemContent": {"tweet_results": {"result": {
        "rest_id": str(post_id),
        "core": {"user_results": {"result": {"core": {"screen_name": user}}}},
        "details": {"full_text": text, "created_at_ms": 1767225600000},
    }}}}}


def test_x_post_row_has_the_template_columns():
    from x_posts import post_row

    assert post_row(_x_post(7), "Richeese Factory", _X_QUERY) == {
        "Brand": "Richeese Factory",
        "Platform": "X",
        "Tanggal": "2026-01-01",
        "Judul": "",
        "Teks postingan": "Richeese gak enak & bikin kecewa",
        "Link": "https://x.com/budi/status/7",
        "Akun penulis": "budi",
        "Kata kunci": "richeese kecewa, gak enak",
        "Kelompok": "Isu",
    }


@pytest.mark.parametrize("entry", [_x_reply(1), _x_post(1, user="KFCIndonesia"), _x_post(1, kind="promoted-tweet"), {},
                                   _x_post(1, text="Kecewa, basi", user="richeese_fan")])
def test_x_post_row_skips_replies_official_accounts_ads_and_posts_without_the_brand(entry):
    from x_posts import post_row

    assert post_row(entry, "KFC Indonesia", _X_QUERY) is None


def _requirements(tmp_path):
    from openpyxl import Workbook

    book = Workbook()
    book.active.title = "Kata kunci"
    for row in (["Sumber", "Brand", "Pencarian", "Target mentah"], ["X", "Richeese Factory", _X_QUERY, 3],
                ["X", "HokBen", "(hokben) (kecewa) since:2025-01-01", 1], ["X dan TikTok", "Total", "teks", "=SUM(D2:D3)"]):
        book.active.append(row)
    template = book.create_sheet("Templat postingan")
    from x_posts import COLUMNS
    template.append(COLUMNS)
    template.append(["contoh"] * len(COLUMNS))
    path = tmp_path / "kebutuhan.xlsx"
    book.save(path)
    return path


def test_x_posts_reads_the_searches_and_lets_own_brands_go_back_to_2023(tmp_path):
    from x_posts import read_searches

    assert read_searches(_requirements(tmp_path)) == [
        ("Richeese Factory", _X_QUERY.replace("since:2025-01-01", "since:2023-01-01").replace("lang:id", "lang:in"), 3),
        ("HokBen", "(hokben) (kecewa) since:2025-01-01", 1),
    ]


def test_x_posts_collects_each_brand_up_to_its_target_and_resumes(tmp_path):
    from x_posts import collect_posts, read_rows

    a, b = "(richeese) (basi)", "(richeese) (kecewa)"
    pages = {a: [[_x_post(30), _x_post(20)], RuntimeError("429")], b: [[_x_post(20), _x_post(5), _x_post(4)]]}
    searches, path = [], tmp_path / "posts.csv"

    def search(query, before):
        searches.append((query, before))
        page = pages[query].pop(0) if pages[query] else []
        if isinstance(page, Exception):
            raise page
        return page

    def run():
        collect_posts([("A", a, 3), ("B", b, 1)], path, search=search, pause=lambda: None)

    with pytest.raises(RuntimeError):
        run()
    pages[a] = [[_x_post(10)]]
    run()

    assert [(row["Brand"], row["Link"].rsplit("/", 1)[1]) for row in read_rows(path)] == [
        ("A", "30"), ("A", "20"), ("A", "10"), ("B", "5")]
    assert searches == [(a, None), (a, 20), (a, 20), (b, None)]


def test_x_posts_fills_the_template_without_the_example_and_without_formulas(tmp_path):
    from openpyxl import load_workbook
    from x_posts import COLUMNS, fill_template

    rows = [dict.fromkeys(COLUMNS, "a"), {**dict.fromkeys(COLUMNS, "b"), "Teks postingan": "=1+1\x0b"}]
    fill_template(_requirements(tmp_path), rows, tmp_path / "hasil.xlsx")

    book = load_workbook(tmp_path / "hasil.xlsx")
    sheet = book["Templat postingan"]
    assert book.sheetnames == ["Templat postingan"]
    assert [[cell.value for cell in row] for row in sheet.iter_rows(max_col=1)] == [["Brand"], ["a"], ["b"]]
    assert (sheet["E3"].value, sheet["E3"].data_type) == ("=1+1", "s")


@pytest.mark.parametrize("status, headers", [(403, {"cf-mitigated": "challenge"}), (200, {})])
def test_x_locked_account_stops_at_once(sleeps, status, headers):
    locked = _XResponse("<html></html>", url="https://x.com/account/access")
    locked.status_code, locked.headers = status, headers
    fake = _SequenceScraper(locked)

    with pytest.raises(RuntimeError, match="locked this account"):
        scraper.generate_request(fake, "GET", "https://x.com/search?q=a", result_transform="x_transform")

    assert fake.calls == 1 and not sleeps


def _with_long_text(entry, text):
    tweet = entry["content"]["itemContent"]["tweet_results"]["result"]
    tweet["note_tweet"] = {"note_tweet_results": {"result": {"text": text}}}
    return entry


def test_x_rows_hold_the_full_text_of_long_posts():
    from x_comments import comment_row
    from x_posts import post_row

    assert comment_row(_with_long_text(_x_reply(1), "panjang &amp; lengkap"))["comment"] == "panjang & lengkap"
    post = _with_long_text(_x_post(1, text="Kecewa https://t.co/x"), "Kecewa sama richeese")
    assert post_row(post, "Richeese Factory", _X_QUERY)["Teks postingan"] == "Kecewa sama richeese"


def test_x_post_row_finds_the_brand_with_an_apostrophe_or_a_line_break():
    from x_posts import post_row

    query = '(mcdonalds OR "pizza hut") (kecewa)'
    assert post_row(_x_post(1, text="McDonald\u2019s kecewa"), "M", query)["Kata kunci"] == "mcdonalds kecewa"
    assert post_row(_x_post(1, text="Pizza\nHut kecewa"), "P", query)["Kata kunci"] == "pizza hut kecewa"


def _collect_section(tmp_path, pages, total, group="Isu", known=()):
    from x_posts import collect_section, read_rows

    searches = []

    def search(query, before):
        searches.append((query, before))
        page = pages[query].pop(0) if pages[query] else []
        if isinstance(page, Exception):
            raise page
        return page

    path = tmp_path / "section.csv"
    try:
        collect_section([("A", "(richeese) (mahal)"), ("B", "(richeese)")], total, path, group, known,
                        search=search, pause=lambda: None)
    finally:
        _collect_section.last = [(r["Brand"], post_id_of(r), r["Kelompok"]) for r in read_rows(path)], searches
    return _collect_section.last


def post_id_of(row):
    return row["Link"].rsplit("/", 1)[1]


def test_x_section_shares_its_total_between_brands_and_skips_known_posts(tmp_path):
    pages = {"(richeese) (mahal)": [[_x_post(9), _x_post(8)], [_x_post(7)]], "(richeese)": [[_x_post(9), _x_post(5)]]}

    rows, searches = _collect_section(tmp_path, pages, 3, known={"https://x.com/budi/status/8"})

    assert rows == [("A", "9", "Isu"), ("B", "5", "Isu"), ("A", "7", "Isu")]
    assert searches == [("(richeese) (mahal)", None), ("(richeese)", None), ("(richeese) (mahal)", 8)]


def test_x_section_resumes_after_a_failure(tmp_path):
    first = {"(richeese) (mahal)": [[_x_post(9)]], "(richeese)": [RuntimeError("locked")]}
    with pytest.raises(RuntimeError):
        _collect_section(tmp_path, first, 3, "Acak")

    rows, searches = _collect_section(tmp_path, {"(richeese) (mahal)": [], "(richeese)": [[_x_post(4)]]}, 3, "Acak")

    assert rows == [("A", "9", "Acak"), ("B", "4", "Acak")]
    assert searches[0] == ("(richeese) (mahal)", 9)


def test_x_plan_keeps_random_posts_apart_and_avoids_ambiguous_words():
    import yaml

    with open("searches/tahap2.yaml", encoding="utf-8") as file:
        plan = yaml.safe_load(file)

    assert {name: (part["group"], part["total"]) for name, part in plan["x"].items()} == {
        "keluhan_sendiri": ("Isu", 400), "keluhan_pesaing": ("Isu", 250), "acak": ("Acak", 300)}
    queries = [query for part in plan["x"].values() for _, query in part["searches"]]
    assert all("lang:in" in query and "since:" in query for query in queries)
    assert not any(word in query for query in queries for word in ("ricis", "mcd", "basi", "bau", "refund"))


# --- YouTube -------------------------------------------------------------------------

def test_youtube_module_asks_for_an_api_key(tmp_path, monkeypatch):
    import shutil

    for folder in ("platform", "params", "headers"):
        (tmp_path / folder).mkdir()
    shutil.copy("platform/youtube.yaml", tmp_path / "platform")
    shutil.copy("params/youtube_search_params.json", tmp_path / "params")
    (tmp_path / "headers/youtube_headers.json").write_text('{"X-goog-api-key": "FIND THIS ITEM IN HEADERS"}')
    monkeypatch.chdir(tmp_path)  # so that the test never uses a real key

    with pytest.raises(ValueError, match="headers/youtube_headers.json"):
        scraper.main(["--module", "youtube.search"])


def test_youtube_transform_returns_the_items():
    from transform_code.youtube_transform import transform

    assert transform(_Response({"kind": "list", "items": [{"id": 1}]})) == [{"id": 1}]
    assert transform(_Response({"kind": "list"})) == []


def _video(video_id, title, description="", channel="Berita"):
    return {"id": video_id, "snippet": {"title": title, "description": description, "channelTitle": channel,
                                        "publishedAt": "2026-01-01T20:00:00Z"}}


def test_youtube_row_has_the_template_columns():
    from youtube_titles import video_row

    assert video_row(_video("abc", "KFC Tutup Gerai", "Isi lengkap"), "KFC Indonesia", ["kfc"], ["rugi", "tutup"]) == {
        "Brand": "KFC Indonesia", "Platform": "YouTube", "Tanggal": "2026-01-02", "Judul": "KFC Tutup Gerai",
        "Teks postingan": "Isi lengkap", "Link": "https://www.youtube.com/watch?v=abc", "Akun penulis": "Berita",
        "Kata kunci": "kfc tutup", "Kelompok": "Isu"}


@pytest.mark.parametrize("video", [
    _video("a", "Ayam goreng tutup"),                      # the title does not name the brand
    _video("a", "KFC buka gerai baru", "#viral #tutup"),   # the issue word is only in the description
    _video("a", "KFC tutup sementara", channel="KFC Indonesia"),
])
def test_youtube_row_skips_other_subjects_and_official_channels(video):
    from youtube_titles import video_row

    assert video_row(video, "KFC Indonesia", ["kfc"], ["rugi", "tutup"]) is None


def test_youtube_collects_brands_evenly_without_repeating_a_video():
    from youtube_titles import collect_videos

    videos = {v["id"]: v for v in [_video("1", "KFC rugi, KFC tutup"), _video("2", "KFC rugi lagi"), _video("3", "KFC tutup"),
                                   _video("4", "HokBen rugi")]}
    found = {"kfc rugi": ["1", "2"], "kfc tutup": ["1", "3"], "hokben rugi": ["4"], "hokben tutup": []}
    calls = []

    def api(module, params):
        calls.append(module)
        if module == "search":
            return [{"id": {"videoId": video_id}} for video_id in found[params["q"]]]
        return [videos[video_id] for video_id in params["id"].split(",")]

    brands = [["KFC Indonesia", "kfc", ["kfc"], "2025-01-01"], ["HokBen", "hokben", ["hokben"], "2025-01-01"]]
    rows = collect_videos({"words": ["rugi", "tutup"], "total": 3, "brands": brands}, api)

    assert [row["Link"][-1] for row in rows] == ["1", "4", "2"]
    assert rows[0]["Kata kunci"] == "kfc rugi, tutup"
    assert calls == ["search", "search", "videos", "search", "search", "videos"]
