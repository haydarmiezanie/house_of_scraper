"""Offline unit tests: no network access needed.

Run with: pytest test_unit.py -v
"""
import csv

import pytest

import scraper
from helpers.load_config import load_config


class _Response:
    def __init__(self, payload):
        self._payload = payload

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
