# Stock Market Watcher

This skill handles explicit requests about a named company's public stock price or performance. It identifies the requested company or ticker, records timestamped stock snapshots in the database, and can create a concise Markdown report. A company or brand mention by itself does not activate the skill.

## Prerequisites & Setup

### Requirements

- Python 3.10 or newer. The command-line script uses only the Python standard library; no package installation is required.
- Internet access to retrieve daily closing-price history and news from Yahoo Finance.
- Outbound HTTPS permission for the process, including any chat sandbox, firewall, or proxy policy.
- Write access to the current working directory for the SQLite database and reports.

For live runs, request outbound HTTPS permission when required. Permission is subject to user approval and policy; the skill cannot grant access or bypass restrictions. Offline fixture runs and initialization do not need network access.

If a command reports WinError 10013 or another socket permission error, the environment denied network access. Check its sandbox, firewall, or proxy policy, then retry only after access is authorized. Yahoo Finance availability and listing coverage are not guaranteed for every company.

### Setup

From the repository root, initialize the local SQLite database:

```bash
python3 scripts/stock_watcher.py init
```

The database is created at `.state/stock_market_watcher.db` and reports are written under `reports/`, both relative to the current working directory. When using an installed skill from another directory, invoke its script by absolute path without changing directories. Use the same working directory on later runs to reuse the watchlist and history; existing state beside the skill is not moved automatically. Runtime data must not be committed, including when the working directory is another repository. If the working directory is not writable, the command reports an error instead of silently using another location.

### Fetch and store a price snapshot

Fetch Yahoo Finance daily closing prices for the last calendar month ending today (the default) and append them to the database:

```bash
python3 scripts/stock_watcher.py price --brand "Microsoft"
```

Each successful normal-mode `price` command stores completed Yahoo Finance regular-session daily closes in `snapshots`, including the exchange session date and capture time. This is historical close data only, not a live or after-hours quote.

It prints net and percentage changes plus significant moves, searches Yahoo Finance for related move news, and writes an initial dated Markdown report under `reports/` with daily closes and available news details. During the skill workflow, the agent adds two fact-grounded paragraphs for each relevant news item: what happened, followed by what it could mean for investors, including relevant risks and uncertainties. Direct CLI runs include source snippets but do not generate those paragraphs. Offline runs use `--fixture` instead; see [price-source details](references/yahoo-finance-prices.md) and [news-source details](references/yahoo-finance-news.md).

### Price data source, retrieval, and coverage

Yahoo Finance is the sole source for the script's price series. The script resolves the requested name through Yahoo Finance's search JSON endpoint, then requests daily chart JSON for the returned equity ticker over the requested date range. It reads the ticker symbol, company name, currency and price precision metadata, chart timestamps, and daily `close` values. Those daily closes are the values stored and compared. See [references/yahoo-finance-prices.md](references/yahoo-finance-prices.md) for endpoint details and coverage limitations.

Use `--months` to set the lookback in calendar months and `--fromdate YYYY-MM-DD` to set the range end. For example:

```bash
python3 scripts/stock_watcher.py price --brand "Microsoft" --months 6 --fromdate 2025-11-16
```

`--fromdate` defaults to today and `--months` defaults to `1`; it must be a positive whole number. Reported net change uses the first and last available daily closing prices in the interval, which can differ from the exact boundary dates when markets are closed.

## Command Workflows

The general workflow is as follows:

1. Parse the natural-language request to identify the brand, requested date range, and whether a comparison with previous snapshots is needed. If no date range is provided, use the last month.
2. Map the brand name to its standardized stock ticker symbol (for example, Google to GOOG).
3. Use Yahoo Finance to resolve the ticker and retrieve its daily closing-price history.
4. Fetch historical daily closing prices for the requested period.
5. Calculate trend metrics such as net price change, percentage change, and daily volatility.
6. Store the brand, ticker, source information, and point-in-time price observations in the local SQLite database. Append new observations to the existing history rather than replacing earlier snapshots.
7. When previous snapshots are available or the request asks for a review, compare the latest prices and calculated changes with prior observations and rank the largest daily movements.
8. For each of the top 2-3 close-to-close moves by absolute percentage change, search Yahoo Finance news, prioritizing articles within three days but considering more distant articles when they have a substantiated connection. The CLI searches date terms but cannot guarantee historical archive coverage; the agent can use web search to discover Yahoo Finance articles. Summarize verified details and disclose unavailable news or inaccessible article text rather than inventing a match.
9. Write a Markdown report with the sources, price trends, top daily moves, related news (or an explicit unavailable/no-match note), and comparison findings.

## What this Skill does not do

This skill package does not:

- Place trades or stock orders, or connect to live brokerage accounts.
- Send private search queries, financial histories, or tracking profiles to third-party services. Public-source requests should include only the information needed to retrieve the requested market data or news.
- Scrape websites or make unauthorized writes to external services. Prefer public market-data sources and use only access methods permitted by the source.
- Bypass paywalls, rate limits, authentication, or other access controls on restricted financial services.

### Summarize versus watch

Use `summarize` for a requested historical summary or stock-performance question:

```bash
python3 scripts/stock_watcher.py summarize --brand "Apple" --months 1
python3 scripts/stock_watcher.py summarize --brand "Apple" --brand "Microsoft"
```

Pass `--brand` once per company to summarize multiple brands in one invocation. A failed symbol gets its own `reports/[ticker]_[YYYYMMDD]_error.md` warning report; successful symbols are still fetched and reported.

Summaries fetch and save daily close snapshots, store matching news, and generate a Markdown report. They do not add the symbol to the watch registry. The existing `price` command remains a backward-compatible summarize alias.

Use `watch` only for an explicit request to track or monitor a brand. Resolve the symbol through Yahoo Finance, ask the user to confirm the resolved ticker, and then add it:

```bash
python3 scripts/stock_watcher.py watch --brand "Apple" --confirmed-ticker "AAPL"
```

Watch mode validates that the confirmation exactly matches Yahoo Finance’s resolved ticker. It writes only to `watched_symbols`; it does not fetch chart history, create snapshots, retrieve news, or write a report.

### Check a watchlist baseline

```bash
python3 scripts/stock_watcher.py watch-check --brand "Apple"
python3 scripts/stock_watcher.py watch-check --brand "Apple" --threshold-percent 5
python3 scripts/stock_watcher.py watch-check --brand "Apple" --brand "MSFT"
```

A newly watched symbol has no baseline until its first successful check. That check saves the latest completed regular-session close and exchange date without triggering an alert. Later checks compare against that baseline, using a strict threshold: exactly meeting the price change threshold does not flag, while values beyond those limits do (either positive or negative). On a new comparable session, the baseline is updated to the latest close and session date. Each brand is handled independently: a failed fetch is reported without changing that symbol's `baseline_price` or `baseline_session_date`, and the remaining brands are still checked. Each failure produces a separate `reports/[ticker]_[YYYYMMDD]_error.md` report with the reason and an explicit not-checked warning.
