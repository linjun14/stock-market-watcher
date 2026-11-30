# Yahoo Finance News Source

The stock watcher uses Yahoo Finance as its **only news-discovery source**. It
searches the public Yahoo Finance search endpoint:

- Endpoint: <https://query1.finance.yahoo.com/v1/finance/search>
- Website: <https://finance.yahoo.com/>

For each selected daily price move, the script searches Yahoo Finance using the
ticker and move date, then the ticker alone. If neither query yields an article
within three days, it also searches the company name with and without the date,
and then searches ticker and company with each of the surrounding six dates,
stopping early when a near-date candidate is found. Search terms are keywords,
not an archive date filter: the endpoint may return only recent items and does
not establish access to Yahoo Finance's complete historical archive. The script
prioritizes results published within three calendar days of the move. If none
are found, it returns up to three closest candidates from the results it could
retrieve, explicitly marking them as outside the window and unverified. Network
errors and rate limits stop or constrain the search rather than being bypassed.

When that search finds no suitable article, the agent should use a permitted
web-search tool with `site:finance.yahoo.com`, ticker or company, relevant
events and dates, widening the search beyond nearby dates as necessary to
discover additional Yahoo Finance articles. Verify the article's source,
publication date, and substantive relevance before using it. A later article
cannot cause an earlier move, though it may provide retrospective context.
Search results and publication proximity alone are not proof of relevance or
causation. If archive access or an article is unavailable,
report the gap; neither method guarantees complete historical coverage.

Yahoo Finance's results may link to articles written by other publishers. The
watcher does not search those publishers or another news aggregator; it keeps
the publisher name and article URL supplied with Yahoo Finance's result for
attribution and reporting. Articles are associated with the price snapshot
for the move date. News timing or topic is presented as possible context, not
proof that an article caused a price change.

The implementation normalizes Yahoo Finance's current and legacy news result
shapes, including title, URL, publication time, publisher, summary, and related
ticker symbols. Network failures and empty results are reported distinctly;
when Yahoo supplies no summary, the report explicitly says so. A retrieved
headline or distant article is not automatically a verified explanation.
