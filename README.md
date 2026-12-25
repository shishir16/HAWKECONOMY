# HawkEconomy

A Textual terminal app for browsing FRED and related public reports. Live sections include rates, volatility, liquidity and quantitative easing, unemployment, inflation, GDP, US debt, energy prices, uncertainty, a calendar, a daily briefing, a historical economic dashboard, CNN Fear & Greed, and About.

## Screenshots

![Market Summary](fred_desk/images/s01.jpg)

![US Economic Calendar](fred_desk/images/s02.jpg)

## Setup

```powershell
python -m pip install -r requirements.txt
python -m fred_desk
```

Or use a launcher, which installs dependencies and starts the app:

- Windows Command Prompt: `run.bat`
- PowerShell: `.\run.ps1`
- macOS / Linux / Git Bash: `./run.sh`

Four HawkEconomy instances in tmux on Linux:

```bash
chmod +x t4.sh
./t4.sh
```

`./t4.sh` opens a 2x2 tmux session named `hawkeconomy-t4`. Run it again to reattach. Set `T4_SESSION` to use a different session name.

Evening snapshots on Linux:

```bash
chmod +x snapshot.sh
./snapshot.sh              # capture today's economy snapshot now
./snapshot.sh --print-cron # show the 5:00 PM CT crontab line
./snapshot.sh --install-cron
```

Cron expression, cache layout, logs, and maintenance are in [batch.md](batch.md).

## License

MIT. See [LICENSE](LICENSE).

## What it does

- Left pane: collapsible Summary, Reports, Calendar, History, and About sections
- Right pane: chart on top, briefing box at the bottom; Calendar shows upcoming US events; Summary scores conditions for US equities; History charts whether the economy is improving or getting worse, and shows CNN Fear & Greed
- Live reports: SOFR, overnight SOFR, fed funds, 10-year Treasury, 10Y-3Y Treasury spread, stock market VIX, bond market MOVE, Fed assets, Fed securities holdings, bank reserves, overnight reverse repo, Treasury cash, M2, unemployment, inflation, GDP growth, real GDP, US federal debt, debt/GDP, WTI, Brent, gasoline, diesel, natural gas, jet fuel, policy and world uncertainty, geopolitical risk, pandemic uncertainty, WHO COVID cases, and UNHCR refugees
- Calendar: next 15 days of high/medium US releases, with Expected and Previous when published; select a linked row to open the matching FRED chart
- Summary: Assessment scores from 1 to 10, including liquidity and QE, plus sector SPDR outlooks for XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV, and XLY
- Daily Briefing: one note that combines the summary scores, today's calendar, and the latest releases
- Historical Economic Dashboard: evening snapshots of the scorecard, with bar charts of the overall score and factor changes
- CNN Fear Greed: History screen for CNN's 0-100 Fear & Greed Index, component scores, and evening captures
- About: hawk ASCII art and a short description of HawkEconomy
- Linux cron: `./snapshot.sh --install-cron` captures a dated economy snapshot and the CNN Fear & Greed Index every evening at 5:00 PM CT. Economy files land under `.cache/snapshots/`; Fear & Greed files land under `.cache/fear_greed/`. See [batch.md](batch.md)
- Grok: set `XAI_API_KEY` or add a key in Settings (`s`), then ask Grok from the Summary screen
- Each series is cached under `.cache/<SERIES_ID>/`
- Cache metadata records the next update time; the app refreshes after that time
- Uncertainty sources: FRED, the Caldara-Iacoviello geopolitical risk file, WHO, and UNHCR
- Volatility sources: FRED VIXCLS for stock-market VIX, and Yahoo Finance ^MOVE for bond-market MOVE
- Fear & Greed source: CNN's public Fear and Greed graph data, captured by the evening snapshot job
- Calendar sources: Investing.com, with Forex Factory as a fallback

## Keys

- `r` refresh the current report, calendar, summary, daily briefing, historical dashboard, or CNN Fear & Greed
- `a` toggle full history vs the default chart window, including CNN Fear & Greed
- `s` open Settings for the Grok API key and model
- `q` quit
- Click a Summary, Reports, Calendar, History, or About heading to collapse or expand that section
