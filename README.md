# Azzurro Review Insights

A local operations dashboard for four Azzurro Hotels properties. It includes a small, clearly identified **synthetic demo dataset** and an import path for review data obtained with permission.

## Start it

Requires Python 3.10+; no third-party packages are needed.

```powershell
python app.py
```

Open http://127.0.0.1:8000. The server creates `data/reviews.db` on first run. To reset the demo database, stop the server and delete that file.

## Update the data

Use **Import CSV** in the dashboard to load an authorized export. CSV headers: `property,review_date,rating,title,positive_text,negative_text,reviewer_country,room_type,stay_month,source,source_review_id`. `property` accepts one of the four dashboard property names. `rating` is on Booking.com's 1-10 scale. A combined `review_text` column can be used in place of positive and negative text. Invalid rows are skipped and summarized; duplicate rows are ignored.

The database deduplicates by source review ID when present, otherwise by a SHA-256 fingerprint of property, date, rating, title, and review text. Reimporting an export is safe. The included `import_csv.py PATH.csv` command uses the same validation and deduplication rules.

## Architecture

- `app.py`: Python standard-library HTTP server, JSON API, SQLite persistence, input validation, sentiment/topic rules, and date-window aggregations.
- `static/`: responsive, dependency-free HTML/CSS/JavaScript dashboard.
- `data/reviews.db`: local SQLite database, created on first run and excluded from version control.
- `import_csv.py`: command-line import path for authorized review exports.
- `data/demo_reviews.csv`: synthetic illustrative sample only; it is not collected from Booking.com and must not be presented as real guest feedback.

The dashboard reports Monday-to-date this week against the same elapsed days of the previous week. It shows average rating, property-level ratings, daily positive/negative counts, topic mentions, and a searchable, filterable feed. Topic labels may overlap. Sentiment and topics use transparent keyword rules; they are useful triage hints, not a substitute for reading the original feedback.

## Review collection and reliability

Booking.com's [current customer terms](https://www.booking.com/content/terms.html) prohibit automated scraping/crawling or other automated access without prior express written permission. This project therefore does **not** scrape Booking.com or automate browser access. Before production use, obtain written authorization and use an approved Booking.com partner/supply integration or an export supplied by the property operator. Load that data through the CSV importer. Keep the upstream source and its review ID in the import file to improve deduplication and traceability. Do not import data you are not authorized to retain or process.

The import path rejects unknown properties, missing/invalid dates, ratings outside 1-10, and empty review text. Errors are row-level so one malformed record does not block the rest. SQLite transactions, source IDs/fingerprints, and idempotent imports support repeat updates. Upstream schema changes require mapping their fields to the documented CSV columns. This local demo has no authentication, scheduled sync, backup, multi-user deployment, or managed database; bind it to localhost only.

## Properties

- Olympic Hotel Paddington - https://www.booking.com/hotel/au/olympic-paddington.html
- Potts Point - https://www.booking.com/hotel/au/venus-potts-point-sydney.html
- Central Sydney - https://www.booking.com/hotel/au/venus-surry-hills.html
- Darling Harbour - https://www.booking.com/hotel/au/chateau-de-venus.html

## Known limitations

The included records are synthetic and seeded relative to the machine's current date so the interface can be explored immediately; all metrics reflect only the data in the local database. Topic and sentiment rules can miss nuance, negation, sarcasm, and multilingual text. Small date windows can have low sample counts. A production collector needs an approved upstream feed, operational monitoring, rate/error handling appropriate to that feed, retention controls, and tests against real authorized data.
