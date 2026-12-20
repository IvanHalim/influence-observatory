# Prepare a CSV for Quick overview

A single column called `text` is enough. Put one post on each row and use quotes around text that includes a comma, a line break or a double quote. Within a quoted field, write a double quote twice. This fictional example includes an optional account, publication time and post ID.

```csv
id,username,created_at,body
p1,riverside,2026-05-04T08:00:00+07:00,"Market open, rain or shine."
p2,orchard,2026-05-04T01:05:00Z,"Market open, rain or shine."
```

After [installation](../README.md), run `influence-observatory analyze "my_posts.csv"`. Leave off the filename to choose a file or try the [fictional Riverside example](../influence_observatory/riverside.csv). Look under **More options** to check the preview or change the columns. Corrections apply to a new analysis. The original CSV stays unchanged.

## What can the file show?

| Columns available | What to expect |
| --- | --- |
| Text | Read the posts and check repeated wording. |
| Text and account | Count known accounts, including how many used the same wording. Matching alone says nothing about agreement. |
| Text and publication time | Inspect daily activity from usable times. A post can have a valid date but no known author. |
| Text, account and publication time | Compare content across accounts and inspect dated histories in the advanced workspace. |
| Shared link | Group repeated HTTP(S) links even without a caption. A permalink to a post is a separate source reference. |

Missing language stays unknown. The built-in civic reading rules cover only a [small English vocabulary](NARRATIVE_CODEBOOK.md). Check attribution in the original before interpreting quoted material. No analysis establishes motives or influence.

## Check the columns

The importer matches headings case-insensitively, treating spaces, hyphens and periods like underscores. Check these common names first.

| Meaning | Accepted headings include |
| --- | --- |
| Post text | `text`, `body`, `content`, `message`, `post_text`, `tweet_text` |
| Account | `account_id`, `username`, `author`, `author_id`, `user_id`, `handle` |
| Publication time | `timestamp`, `created_at`, `date`, `published_at`, `posted_at` |
| Post ID | `post_id`, `id`, `tweet_id`, `status_id` |
| Shared link | `url`, `link`, `shared_url`, `shared_link` |
| Source reference | `source_url`, `source_link`, `permalink`, `post_url` |
| Language | `language`, `lang`, `language_code` |
| Platform | `platform_namespace`, `platform` |

If both `body` and `text` appear, choose the one that contains the post. Ambiguous optional fields stay unused until you select one. Check **Additional source columns** for detected context such as quoted text. Assigning a column to a new role clears its previous role. Check that an author column contains distinct account identifiers. Two people can use the same name. Platform namespaces help distinguish identical identifiers across platforms.

The preview shows up to five data rows and 160 characters per cell. The report retains original cell values, including unselected columns. Repeated or blank headings get distinct labels. The import metadata keeps their original names and positions. If the first row contains data, turn off the header setting and select a numbered column.

- Use UTF-8, with or without a byte order mark. The importer also recognizes UTF-16 with a byte order mark. For an older file, choose Windows-1252 or Latin-1 only when you know its encoding. An undecodable byte stops reading.
- Choose comma, semicolon, tab or vertical bar if the detected separator gives the wrong columns. Automatic detection looks for recognized headings and consistent widths across the first few records. It asks for a choice on ties. A malformed quoted record can require repair in the source.
- Prefer ISO dates with a UTC offset or `Z`. For an ambiguous date such as `04/05/2026`, select day first or month first. Epoch values need explicit seconds or milliseconds. Observation and collection times do not substitute for publication times.
- **Set time zone** only for local timestamps whose zone you know. For example, use `Asia/Jakarta` for Jakarta local time. Explicit offsets take precedence. A date without a clock starts at local midnight once a zone is supplied. Charts use UTC, so this can change the calendar date. Avoid drawing conclusions about precise timing from date-only values. Missing times, invalid dates and ambiguous or skipped daylight saving times stay outside the timeline. Other findings can still use those posts.

## Which rows count?

The quick run checks the first **500 data rows in file order**, or all rows if there are fewer. A quoted multiline post is one row. Blank lines outside records are skipped. Rows later excluded as invalid or duplicate still occupy their place in the selection. A file sorted by time can leave entire weeks outside the overview. Findings describe only the selected part. If that part has no usable posts, the correction screen offers a full retry for files up to 10,000 rows. Use **Open advanced workspace** and **Run deeper analysis** to try the entire file within resource limits. [Measured examples](QUICK_MEASUREMENTS.md) show what the quick selection can miss.

Within the selected rows, each retained, unconflicted post with usable text or a valid shared URL counts once. Two different post IDs can repeat the same words. An exact duplicate of the same platform post ID counts once with multiple source locations. Conflicting versions of one ID stay out of findings, with the first flagged and subsequent versions in the import issues. Without a platform post ID, each row stays separate, even with identical wording. A generated `csv-row-…` key uses the source digest and starting line. The record marks it with `source_row_id` and the original cell stays unchanged. Keep the original file with the report, since editing or reordering rows changes this identity.

Repeated wording uses the existing text normalization for Unicode compatibility forms, case and whitespace. Punctuation and wording changes can split groups. Link matching uses the existing URL normalization, which removes fragments and common tracking parameters. Both require at least two posts and can include posts from one account or different days. The advanced workspace applies separate date, account and pair requirements. Corrections to source or analytical settings can require a fresh review.

Local CSV limits are 16 MiB, one million scanned data rows, 128 columns and 200 characters per heading. A full run supports at most 10,000 data rows. Oversized text above 20,000 characters or a shared URL above 4,000 can exclude a row. Very large cells can exceed the CSV reader's field limit. Shorten unusually long headings on wide tables if their repeated JSON keys exceed the 32 MiB source-column budget. A dense file can hit comparison limits even under these sizes.

Standard quote, reply, repost and parent fields stay available for [deeper inspection](WORKFLOWS.md). Other columns, including any observation values, remain in the original records. For a separate file of dated observations or a Social Confluence export manifest, use the [dataset workflow](DATASET_CONTRACT.md). The overview starts from a supplied file and performs no collection.
