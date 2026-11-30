import errno
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from datetime import date


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "stock_watcher.py"
spec = importlib.util.spec_from_file_location("stock_watcher", SCRIPT)
watcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watcher)


class NetworkResolutionTests(unittest.TestCase):
    def test_denied_socket_fails_fast_with_actionable_message(self):
        denied = PermissionError(errno.EACCES, "socket access denied")
        with patch.object(watcher, "urlopen", side_effect=URLError(denied)) as request, \
             patch.object(watcher.retry_time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "network access.*permission"):
                watcher.fetch_json("https://query1.finance.yahoo.com/v1/finance/search?q=Apple")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()

    def test_direct_permission_error_is_handled(self):
        with patch.object(watcher, "urlopen", side_effect=PermissionError(errno.EACCES, "denied")):
            with self.assertRaisesRegex(RuntimeError, "network access.*permission"):
                watcher.fetch_json("https://query1.finance.yahoo.com/v1/finance/search?q=Apple")

    def test_windows_10013_is_reported_as_denied(self):
        denied = OSError(10013, "socket access denied")
        with patch.object(watcher, "urlopen", side_effect=URLError(denied)) as request:
            with self.assertRaisesRegex(watcher.NetworkAccessDenied, "network access.*permission"):
                watcher.fetch_json("https://query1.finance.yahoo.com/v1/finance/search?q=Apple")
        self.assertEqual(request.call_count, 1)

    def test_rate_limit_does_not_retry_or_switch_hosts(self):
        error = HTTPError("https://query1.finance.yahoo.com", 429, "rate limited", {}, None)
        with patch.object(watcher, "urlopen", side_effect=error) as request, \
             patch.object(watcher.retry_time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "rate limit"):
                watcher.fetch_json("https://query1.finance.yahoo.com/v1/finance/search?q=Apple")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()

    def test_denied_news_lookup_does_not_repeat_queries(self):
        with patch.object(watcher, "fetch_json", side_effect=watcher.NetworkAccessDenied("denied")) as fetch:
            with self.assertRaises(watcher.NetworkAccessDenied):
                watcher.fetch_related_news("AAPL", date(2024, 1, 1), "Apple")
        fetch.assert_called_once()

    def test_company_queries_run_if_ticker_news_is_not_near_move(self):
        def article(day, url):
            return {"title": "Example news", "link": url,
                    "pubDate": day + "T12:00:00Z", "relatedTickers": ["EX"]}
        queries = []

        def search(url):
            query = parse_qs(urlparse(url).query)["q"][0]
            queries.append(query)
            if query == "Example Corp 2024-01-10":
                return {"news": [article("2024-01-10", "https://example.com/near")]}
            return {"news": [article("2024-02-01", "https://example.com/far")]}

        with patch.object(watcher, "fetch_json", side_effect=search):
            articles = watcher.fetch_related_news("EX", date(2024, 1, 10), "Example Corp")
        self.assertIn("Example Corp 2024-01-10", queries)
        self.assertEqual([a["url"] for a in articles], ["https://example.com/near"])

    def test_nearby_ticker_news_does_not_trigger_extra_searches(self):
        item = {"title": "Example", "link": "https://example.com/1",
                "pubDate": "2024-01-10T12:00:00Z", "relatedTickers": ["EX"]}
        with patch.object(watcher, "fetch_json", return_value={"news": [item]}) as fetch:
            articles = watcher.fetch_related_news("EX", date(2024, 1, 10), "Example Corp")
        self.assertEqual(len(articles), 1)
        self.assertEqual(fetch.call_count, 2)

    def test_historical_search_uses_neighboring_dates(self):
        item = {"title": "Example", "link": "https://example.com/historical",
                "pubDate": "2024-01-09T12:00:00Z", "relatedTickers": ["EX"]}
        queries = []

        def search(url):
            query = parse_qs(urlparse(url).query)["q"][0]
            queries.append(query)
            return {"news": [item] if query == "EX 2024-01-09" else []}

        with patch.object(watcher, "fetch_json", side_effect=search):
            articles = watcher.fetch_related_news("EX", date(2024, 1, 10), "Example Corp")
        self.assertIn("EX 2024-01-09", queries)
        self.assertEqual([a["url"] for a in articles], ["https://example.com/historical"])

    def test_outside_window_is_returned_as_unverified_context(self):
        item = {"title": "Distant", "link": "https://example.com/distant",
                "pubDate": "2024-02-01T12:00:00Z", "relatedTickers": ["EX"]}
        with patch.object(watcher, "fetch_json", return_value={"news": [item]}):
            articles = watcher.fetch_related_news("EX", date(2024, 1, 10), "Example Corp")
        self.assertEqual([a["url"] for a in articles], ["https://example.com/distant"])

        quote = watcher.fixture_quote({"ticker": "EX", "observations": [
            {"session_date": "2024-01-09", "price": 100},
            {"session_date": "2024-01-10", "price": 110},
        ]}, "Example")
        moves = watcher.significant_moves(quote)
        with tempfile.TemporaryDirectory() as directory:
            path = watcher.write_report(quote, Path(directory), date(2024, 1, 9),
                                        date(2024, 1, 10), moves, {"2024-01-10": articles})
            report = path.read_text(encoding="utf-8")
        self.assertIn("outside the preferred three-day window", report)
        self.assertIn("relevance to this move is unverified", report)

    def test_distant_candidates_are_ordered_by_date_and_bounded(self):
        def item(day):
            return {"title": "Example", "link": f"https://example.com/{day}",
                    "pubDate": day + "T12:00:00Z", "relatedTickers": ["EX"]}
        items = [item("2024-01-30"), item("2024-01-15"), item("2024-01-20"), item("2024-01-14")]
        with patch.object(watcher, "fetch_json", return_value={"news": items}):
            articles = watcher.fetch_related_news("EX", date(2024, 1, 10), "Example Corp")
        self.assertEqual([a["url"].rsplit("/", 1)[-1] for a in articles],
                         ["2024-01-14", "2024-01-15", "2024-01-20"])

    def test_inclusive_three_day_window_excludes_four_day_results(self):
        def item(day):
            return {"title": "Example", "link": f"https://example.com/{day}",
                    "pubDate": day + "T12:00:00Z", "relatedTickers": ["EX"]}
        items = [item("2024-01-06"), item("2024-01-07"),
                 item("2024-01-13"), item("2024-01-14")]
        with patch.object(watcher, "fetch_json", return_value={"news": items}):
            articles = watcher.fetch_related_news("EX", date(2024, 1, 10), "Example Corp")
        self.assertEqual({a["url"] for a in articles},
                         {"https://example.com/2024-01-07", "https://example.com/2024-01-13"})

    def test_missing_news_and_summary_are_explicit_in_reports(self):
        quote = watcher.fixture_quote({"ticker": "EX", "observations": [
            {"session_date": "2024-01-01", "price": 100},
            {"session_date": "2024-01-02", "price": 110},
            {"session_date": "2024-01-03", "price": 105},
        ]}, "Example")
        moves = watcher.significant_moves(quote)
        article = {"title": "Example news", "url": "https://example.com/a",
                   "published_at": "2024-01-02T12:00:00+00:00",
                   "publisher": "Publisher", "summary": None, "related_tickers": {"EX"}}
        with tempfile.TemporaryDirectory() as directory:
            path = watcher.write_report(quote, Path(directory), date(2024, 1, 1),
                                        date(2024, 1, 3), moves, {"2024-01-02": [article]})
            report = path.read_text(encoding="utf-8")
        self.assertIn("Summary: Not provided by Yahoo Finance", report)
        self.assertIn("No related news article was returned", report)

    def test_news_denial_preserves_price_report(self):
        quote = watcher.fixture_quote({
            "ticker": "EXAMPLE",
            "observations": [
                {"session_date": "2024-01-01", "price": 100},
                {"session_date": "2024-01-02", "price": 110},
                {"session_date": "2024-01-03", "price": 105},
            ],
        }, "Example")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db = watcher.initialize_project(root)
            with patch.object(watcher.Path, "cwd", return_value=root), \
                 patch.object(watcher, "fetch_stock_history", return_value=quote), \
                 patch.object(watcher, "fetch_related_news", side_effect=watcher.NetworkAccessDenied("denied")) as news, \
                 redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                watcher.summarize_brand("Example", date(2024, 1, 1), date(2024, 1, 3), db, {"ticker": "EXAMPLE"})
            report = next((root / "reports").glob("EXAMPLE_*.md"))
            self.assertEqual(report.read_text(encoding="utf-8").count("Related news lookup failed: denied"), 2)
            news.assert_called_once()

    def test_uppercase_company_is_resolved_via_search(self):
        search = {"quotes": [
            {"symbol": "NVDA", "quoteType": "EQUITY", "longname": "NVIDIA Corporation"}
        ]}
        with patch.object(watcher, "fetch_json", return_value=search) as fetch:
            resolved = watcher.resolve_equity("NVIDIA")
        self.assertEqual(resolved["ticker"], "NVDA")
        fetch.assert_called_once()

    def test_exact_ticker_match_is_preferred(self):
        search = {"quotes": [
            {"symbol": "AAPL.MX", "quoteType": "EQUITY", "shortname": "Apple"},
            {"symbol": "AAPL", "quoteType": "EQUITY", "shortname": "Apple Inc."},
        ]}
        with patch.object(watcher, "fetch_json", return_value=search):
            self.assertEqual(watcher.resolve_equity("AAPL")["ticker"], "AAPL")


if __name__ == "__main__":
    unittest.main()