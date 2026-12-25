# HawkEconomy batch snapshots

This note covers the evening economy snapshot job: how to schedule it, where files land, and how to maintain the cache.

The job refreshes every live report series, scores the economy, writes a dated snapshot, and captures CNN's Fear & Greed Index. The HawkEconomy **History → Economic Dashboard** screen reads the economy snapshots. **History → CNN Fear Greed** reads the sentiment cache.

## What the job does

1. Changes into the repository root.
2. Sets `TZ=America/Chicago` unless `TZ` is already set.
3. Force-refreshes every available report series into the local cache.
4. Builds the same 1-10 market summary used by the desk.
5. Writes one snapshot for the current Chicago calendar date.
6. Captures CNN Fear & Greed and writes `.cache/fear_greed/latest.json` plus a dated file.
7. Appends start/finish lines to the cron log.

A second run on the same Chicago date overwrites that day's snapshot. Older dates are left unchanged.

The snapshot date is the America/Chicago date at capture time, not the FRED observation date. A Friday 5:00 PM CT run is stored as that Friday, even if some series last printed earlier in the week.

## Requirements

- Linux with `cron` / `crontab`
- `bash`
- Python 3 on `PATH` as `python3` or `python`
- Project dependencies installed:

```bash
python3 -m pip install -r requirements.txt
```

- Network access to FRED, CNN Fear & Greed, and the other public sources used by the desk
- Execute permission on the launcher:

```bash
chmod +x snapshot.sh
```

Cron uses a minimal environment. If `python3` is not on cron's `PATH`, either install Python system-wide or set `PATH` in the crontab.

## Manual commands

Run these from the repository root.

| Command | Purpose |
| --- | --- |
| `./snapshot.sh` | Capture today's snapshot now |
| `python3 -m fred_desk snapshot` | Same capture, without the shell wrapper |
| `python3 -m fred_desk --snapshot` | Alias for the module command |
| `python3 -m fred_desk fear-greed` | Capture only CNN Fear & Greed |
| `python3 -m fred_desk.fear_greed` | Same Fear & Greed capture as a standalone module |
| `./snapshot.sh --print-cron` | Print the crontab lines for this checkout |
| `./snapshot.sh --install-cron` | Append the job to the current user's crontab |

`--install-cron` does nothing if this checkout's `snapshot.sh` is already listed.

## Cron expression

The scheduled job is:

```cron
CRON_TZ=America/Chicago
0 17 * * * /absolute/path/to/FRED/snapshot.sh
```

Field by field:

| Field | Value | Meaning |
| --- | --- | --- |
| Minute | `0` | At the top of the hour |
| Hour | `17` | 5:00 PM |
| Day of month | `*` | Every day |
| Month | `*` | Every month |
| Day of week | `*` | Every weekday and weekend |

`CRON_TZ=America/Chicago` keeps the run at 5:00 PM Central Time through both CST and CDT. Use an absolute path. Cron does not start in the repository directory; `snapshot.sh` changes into its own directory after launch.

Print the exact lines for the current checkout:

```bash
./snapshot.sh --print-cron
```

Install them:

```bash
./snapshot.sh --install-cron
```

Or edit the crontab by hand:

```bash
crontab -e
```

Confirm the job is installed:

```bash
crontab -l
```

If the local cron daemon ignores `CRON_TZ`, keep the machine clock on America/Chicago, or convert 5:00 PM Central to the server timezone and update the hour field. During standard time, 5:00 PM CST is 23:00 UTC. During daylight time, 5:00 PM CDT is 22:00 UTC.

## Cache locations

All batch and desk cache files live under `.cache/` in the repository root. Git ignores that directory.

```
.cache/
  <SERIES_ID>/
    observations.csv
    meta.json
  snapshots/
    YYYY-MM-DD.json
    index.json
    cron.log
  fear_greed/
    latest.json
    YYYY-MM-DD.json
```

### Series cache

Each live series is stored in its own folder, for example:

- `.cache/UNRATE/observations.csv`
- `.cache/UNRATE/meta.json`
- `.cache/WALCL/observations.csv`
- `.cache/WALCL/meta.json`

`observations.csv` is the downloaded history. `meta.json` records the last value, fetch time, source update stamp, and next expected update. The interactive desk reuses a series until that next-update time. The evening batch job ignores freshness and force-refreshes every series.

### Snapshot cache

| File | Contents |
| --- | --- |
| `.cache/snapshots/YYYY-MM-DD.json` | One economy snapshot for that Chicago date |
| `.cache/snapshots/index.json` | Date, capture time, overall score, and filename for each snapshot |
| `.cache/snapshots/cron.log` | Append-only log from `snapshot.sh` |

A snapshot JSON file includes:

- `date` and `captured_at` in America/Chicago
- `overall` score from 1 to 10
- factor scores, readings, and reasons
- sector SPDR scores and outlooks
- latest print for each loaded series
- `missing` series, if any download failed
- summary notes

The dashboard loads every `YYYY-MM-DD.json` file in date order. `index.json` is rewritten after each successful capture.

### Fear & Greed cache

| File | Contents |
| --- | --- |
| `.cache/fear_greed/latest.json` | Most recent CNN Fear & Greed capture, including history and component scores |
| `.cache/fear_greed/YYYY-MM-DD.json` | Evening capture for that Chicago date |

A Fear & Greed JSON file includes the CNN score, rating, prior close, 1-week / 1-month / 1-year comparisons, daily history from 2021-02-01, and the seven component scores. **History → CNN Fear Greed** reads `latest.json` and the dated files.

## Logs and status

Watch the latest cron output:

```bash
tail -n 50 .cache/snapshots/cron.log
```

A successful run looks like:

```
[2026-12-25 17:00:01 CST] starting economy snapshot
Saved 2026-12-25 snapshot  overall 6/10  36 series  -> /path/to/FRED/.cache/snapshots/2026-12-25.json
Saved CNN Fear & Greed  54.3 Neutral  -> 2026-12-25
[2026-12-25 17:02:10 CST] snapshot finished
```

Exit status:

- `0` — economy snapshot and CNN Fear & Greed written
- `1` — capture failed, usually because no summary series could be loaded or CNN Fear & Greed could not be saved

If some series fail but at least one summary series loads, the job still writes a snapshot and lists the missing series on stderr. Those names are also stored in the snapshot's `missing` array.

The dashboard can also capture a snapshot immediately: open **History → Economic Dashboard** and press `r`. That refresh also recaptures CNN Fear & Greed. Open **History → CNN Fear Greed** and press `r` to refresh only the sentiment cache.

## Maintenance

### Re-run a missed evening

```bash
./snapshot.sh
```

This writes or replaces **today's** Chicago date. It does not backfill a previous date.

### Rebuild the snapshot index

The desk reads the dated JSON files directly. If `index.json` is missing or stale, run the snapshot job again, or delete `index.json` and capture once more. The next successful capture rewrites the index from the dated files.

### Remove one bad snapshot

```bash
rm .cache/snapshots/2026-12-25.json
```

Then run `./snapshot.sh` if that date should be recaptured. Delete `index.json` as well if you want the index rewritten on the next capture.

### Prune old history

Snapshots are kept until you delete them. To keep the last 90 days:

```bash
find .cache/snapshots -name '????-??-??.json' -mtime +90 -delete
rm -f .cache/snapshots/index.json
```

The dashboard will keep working from the remaining dated files. The next capture rebuilds `index.json`.

### Clear series cache only

To force the interactive desk to download fresh series without deleting snapshot history:

```bash
find .cache -mindepth 1 -maxdepth 1 -type d ! -name snapshots ! -name fear_greed -exec rm -rf {} +
```

Do not delete `.cache/snapshots/` unless you intend to erase dashboard history. Do not delete `.cache/fear_greed/` unless you intend to erase Fear & Greed captures.

### Clear the whole cache

```bash
rm -rf .cache
```

The next desk launch or snapshot run recreates the folders it needs. Dashboard history starts over.

### Rotate the cron log

`cron.log` is append-only. Trim it when it grows:

```bash
tail -n 200 .cache/snapshots/cron.log > .cache/snapshots/cron.log.tmp
mv .cache/snapshots/cron.log.tmp .cache/snapshots/cron.log
```

### Update the checkout path

If the repository moves, remove the old crontab line and install again:

```bash
crontab -e
./snapshot.sh --install-cron
```

`--install-cron` matches on the current absolute `snapshot.sh` path, so a moved checkout looks like a new job.

### Uninstall the cron job

```bash
crontab -e
```

Delete the `CRON_TZ=America/Chicago` line and the `snapshot.sh` line for this checkout.

## Troubleshooting

**`/usr/bin/env: 'bash\r': No such file or directory`**  
`snapshot.sh` has Windows CRLF line endings. Convert it to LF and keep `*.sh text eol=lf` in `.gitattributes`.

**`Permission denied`**  
Run `chmod +x snapshot.sh`.

**`Python was not found on PATH`**  
Install Python 3, or add its directory to cron's `PATH`.

**`Economy snapshot failed`**  
Check network access, then run `./snapshot.sh` by hand and read `.cache/snapshots/cron.log`. A total failure means no summary series loaded.

**Dashboard says no snapshots**  
Confirm `.cache/snapshots/YYYY-MM-DD.json` exists, then press `r` on the dashboard or run `./snapshot.sh`.

**CNN Fear and Greed capture failed**  
CNN rejects requests without a browser User-Agent and CNN Origin/Referer. The snapshot job already sends those headers. Check network access, then run `python3 -m fred_desk fear-greed`.

**CNN Fear Greed screen is empty**  
Confirm `.cache/fear_greed/latest.json` exists, then press `r` on **History → CNN Fear Greed** or run `./snapshot.sh`.

**Job ran at the wrong hour**  
Check `crontab -l` for `CRON_TZ=America/Chicago` and hour `17`. Confirm the daemon honors `CRON_TZ`.

**Cron ran, but the dashboard did not change**  
The desk reads snapshot files when History is opened or refreshed. Press `r` on **History → Economic Dashboard** or **History → CNN Fear Greed**.
