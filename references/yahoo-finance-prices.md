# Yahoo Finance Price Data

## Price series

Yahoo Finance is the sole source for the stock watcher's price series. It uses
provider daily `close` values for the requested historical range, excluding
`adjclose`, live quotes, and after-hours prints. A value described as “current”
in a user request is the latest available completed daily close, not a
real-time price.

## Retrieval

The CLI uses Python's standard-library `urllib` to make HTTPS requests and
parse JSON; it does not render web pages. The price workflow makes two requests:

1. Ticker resolution: `https://query1.finance.yahoo.com/v1/finance/search`,
   with the requested company or ticker as `q`. The script selects the first
   returned equity result with a symbol, preferring an exact ticker match.
   Company names, including uppercase names, are searched rather than assumed
   to be ticker symbols.
2. Daily history:
   `https://query1.finance.yahoo.com/v8/finance/chart/{symbol}`, with
   `period1`, `period2`, and `interval=1d`. The period values are Unix
   timestamps delimiting the requested date range.

From the chart JSON, the script reads `meta.longName` or `meta.shortName` for
the company name, `meta.currency` and `meta.priceHint` for display, the
`timestamp` array for observation times, and `indicators.quote[0].close` for
prices. It pairs each timestamp with its close, stores the source timestamp as
UTC, and derives the exchange-local session date from
`meta.exchangeTimezoneName`. It skips non-numeric closes.

The current session's bar is omitted until the regular-session end time from
`meta.currentTradingPeriod` has passed. SQLite stores the exchange-local
session date in `exchange_session_date` and the UTC retrieval time in
`captured_at`; for example, a weekend retrieval may store Friday's session date
with a Saturday or Sunday capture timestamp. The legacy `observed_at` field
retains the provider timestamp. The script does not read or store intraday or
after-hours fields.

Ticker search results are not disambiguated by exchange. If several equity
matches are possible and none exactly matches the requested ticker, the first
result is used. Confirm the ticker when a company name could refer to more than
one listed company.

## Exchange coverage and limitations

Primary coverage is intended for U.S.-listed NYSE and Nasdaq equities where
Yahoo Finance returns a matching symbol and chart data. The script does not
filter or validate the listing exchange, so availability depends entirely on
Yahoo Finance's search and chart responses. It does not establish reliable
coverage for Canadian exchanges, international markets, OTC securities, or
illiquid tickers. Those symbols may require an exchange suffix and may have
missing history, different currencies, or different data timing.

The script reports the currency and dates supplied by Yahoo Finance; it does
not verify exchange calendars, fill missing observations, or validate data
latency. Yahoo Finance data can be delayed, so results must remain historical
rather than real-time. Confirm the resolved ticker and observation dates before
presenting a result.
