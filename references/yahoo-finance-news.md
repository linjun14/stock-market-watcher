# Yahoo Finance News Source

Yahoo Finance is the stock watcher’s sole news-discovery source. It searches
the public Yahoo Finance search endpoint:

- Endpoint: <https://query1.finance.yahoo.com/v1/finance/search>
- Website: <https://finance.yahoo.com/>

For each selected daily price move, the script searches first by ticker and move
date, then by ticker alone. If neither yields an article within three calendar
days, it tries the company name with and without the date, followed by ticker
and company searches across the surrounding six dates. It stops early when a
near-date candidate is found.

Search terms are keywords, not server-side archive date filters. The endpoint
may return only recent items and does not provide complete historical archive
coverage. The script prioritizes results published within three calendar days
of the move. Otherwise, it returns up to three closest candidates retrieved,
explicitly marking each as outside the window and unverified. Network failures
and rate limits stop or constrain the search; they are not bypassed.

If Yahoo Finance returns no suitable article, the agent may use a permitted
web-search tool with `site:finance.yahoo.com`, the ticker or company, relevant
events, and nearby or broader dates. Verify the article's source, publication
date, and substantive relevance before using it. A later article cannot cause
an earlier move, although it may provide retrospective context.

Search proximity and publication timing alone do not establish relevance or
causation. Yahoo results may link to articles written by other publishers;
the watcher preserves the publisher name and URL supplied by Yahoo Finance, but
it does not search those publishers or another news aggregator. Articles are
linked to the snapshot for the move date and presented as possible context, not
as proof of causation.

The implementation normalizes Yahoo's current and legacy news result shapes,
including title, URL, publication time, publisher, summary, and related ticker
symbols. Network failures and empty results are reported separately; if Yahoo
supplies no summary, the report says so explicitly. A headline or distant
article is not automatically a verified explanation.
