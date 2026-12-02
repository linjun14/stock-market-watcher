# Yahoo Finance News Source

The stock watcher uses Yahoo Finance as its **only news source**. The CLI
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
returns only results published within three calendar days of the move, marked
as unverified candidates. It does not substitute today's headlines for an old
move. If none are found, it provides date-bounded ticker and company queries
for an agent to use with a permitted web-search tool. Network errors and rate
limits stop or constrain the search rather than being bypassed.

When that search finds no suitable article, the agent must use an available
permitted web-search tool with `site:finance.yahoo.com`, ticker or company,
relevant events and dates, widening the search beyond nearby dates as necessary
to discover additional Yahoo Finance articles. Follow the three distinct
searches in the skill's Historical News Search Protocol for each move. A
price-history page, unrelated result, inaccessible article, or empty first
search is not a reason to stop; continue with the next permitted search. The
provided `after:` and
`before:` bounds cover the three calendar days around the move on search
engines that interpret them as exclusive; check results' actual dates rather
than trusting the filter. Prefer an accessible article and verify its source,
publication date, and company or sector context. A direct connection to the
price move is not required: summarize suitable company or sector news as
context without implying it caused the move. If full text is inaccessible,
summarize only details supported by an already available source snippet or
search listing, label the summary as limited, and mark unverified metadata.
Never bypass a rate limit or other restriction. A later article cannot cause an
earlier move, though it may provide retrospective context.
Search results and publication proximity alone are not proof of relevance or
causation. If archive access or an article is unavailable,
report the gap in both the conversation and the Markdown report; neither method
guarantees complete historical coverage or a related summary for every move.

Yahoo Finance's results may link to articles written by other publishers. The
watcher does not use those publishers as independent news sources; it keeps
the publisher name and article URL supplied with Yahoo Finance's result for
attribution and reporting. Articles are associated with the price snapshot
for the move date. News timing or topic is presented as possible context, not
proof that an article caused a price change.

The implementation normalizes Yahoo Finance's current and legacy news result
shapes, including title, URL, publication time, publisher, summary, and related
ticker symbols. Network failures and empty results are reported distinctly;
when Yahoo supplies no summary, the report explicitly says so. A retrieved
headline or distant article is not automatically a verified explanation.
