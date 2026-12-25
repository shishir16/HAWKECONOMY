from __future__ import annotations

import asyncio

from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    Static,
    Tree,
)
from textual_plotext import PlotextPlot

from fred_desk.about import APP_NAME, about_markup, load_hawk_ascii
from fred_desk.briefing import build_daily_briefing, load_briefing_snapshots
from fred_desk.calendar import (
    CalendarResult,
    build_calendar_briefing,
    fetch_economic_calendar,
    format_event_when,
)
from fred_desk.calendar_links import matching_report_id, matching_report_label
from fred_desk.energy import ENERGY_SERIES, build_energy_briefing
from fred_desk.fear_greed import (
    FearGreedSnapshot,
    fear_greed_briefing,
    load_fear_greed_latest,
    load_fear_greed_snapshots,
    load_or_capture_fear_greed,
    rating_label,
    window_fear_greed_history,
)
from fred_desk.fiscal import build_fiscal_briefing, quarter_label
from fred_desk.fred import FetchError, SeriesSnapshot, load_series
from fred_desk.grok import GrokError, ask_grok
from fred_desk.inflation import build_inflation_briefing, display_observations
from fred_desk.labor import build_labor_briefing, format_value, window_observations
from fred_desk.liquidity import LIQUIDITY_SERIES, build_liquidity_briefing
from fred_desk.rates import EMA_SERIES, RATE_SERIES, build_rates_briefing, ema_observations
from fred_desk.reports import REPORT_GROUPS, REPORTS, ReportSpec, report_by_id
from fred_desk.series import series_by_id
from fred_desk.settings import Settings, load_settings, save_settings
from fred_desk.snapshot import (
    EconomySnapshot,
    capture_snapshot,
    dashboard_briefing,
    factor_changes,
    load_snapshots,
    overall_change,
    trend_label,
)
from fred_desk.sofr import build_sofr_briefing
from fred_desk.summary import (
    MarketSummary,
    build_market_summary,
    load_summary_snapshots,
    summary_briefing,
    summary_context,
)
from fred_desk.uncertainty import UNCERTAINTY_SERIES, build_uncertainty_briefing
from fred_desk.volatility import VOLATILITY_SERIES, build_volatility_briefing

CALENDAR_ID = "economic-calendar"
SUMMARY_ID = "market-summary"
BRIEFING_ID = "daily-briefing"
ABOUT_ID = "about"
DASHBOARD_ID = "historical-dashboard"
FEAR_GREED_ID = "cnn-fear-greed"
FEAR_GREED_YEARS = 2
DEFAULT_GROK_QUESTION = (
    "Using these HawkEconomy readings, assess whether conditions are favorable "
    "for US equities and which sector SPDRs look most and least supported."
)


class FredDeskApp(App[None]):
    TITLE = APP_NAME
    SUB_TITLE = "Economic reports, calendar, summary, briefing, and history"
    CSS = """
    Screen {
        layout: vertical;
    }

    #body {
        height: 1fr;
    }

    #nav-pane {
        width: 28;
        border-right: solid $primary;
        background: $boost;
    }

    #nav-title {
        padding: 1 1 0 1;
        text-style: bold;
        color: $accent;
    }

    #nav-tree {
        height: 1fr;
        padding: 0 1;
    }

    #main-pane {
        width: 1fr;
    }

    #chart-pane, #calendar-pane, #summary-pane, #briefing-pane, #about-pane, #dashboard-pane, #fear-greed-pane {
        height: 1fr;
        padding: 0 1;
    }

    #about-split {
        height: 1fr;
    }

    #about-art-pane {
        width: 62;
        border-right: solid $primary;
        padding: 1 1;
    }

    #about-copy-pane {
        width: 1fr;
        padding: 1 2;
    }

    #about-art {
        width: auto;
    }

    #series-title, #calendar-title, #summary-title, #briefing-title, #dashboard-title, #fear-greed-title {
        padding: 1 0 0 0;
        text-style: bold;
    }

    #series-stats, #calendar-meta, #summary-meta, #briefing-meta, #dashboard-meta, #fear-greed-meta {
        color: $text-muted;
        padding-bottom: 1;
    }

    #briefing-body {
        height: 1fr;
        overflow-y: auto;
    }

    #series-chart, #calendar-table {
        height: 1fr;
    }

    #summary-scroll, #dashboard-scroll, #fear-greed-scroll {
        height: 1fr;
    }

    #overall-chart, #factor-chart, #fear-greed-chart, #fear-greed-components {
        height: 14;
        margin-bottom: 1;
    }

    #dashboard-table, #fear-greed-table {
        height: 10;
        margin-bottom: 1;
    }

    #assessment-table, #sector-table {
        height: 12;
        margin-bottom: 1;
    }

    #grok-row {
        height: 3;
        margin-bottom: 1;
    }

    #grok-question {
        width: 1fr;
    }

    #grok-answer {
        height: 8;
        overflow-y: auto;
        margin-bottom: 1;
    }

    #settings-dialog {
        width: 72;
        height: auto;
        padding: 1 2;
        border: solid $accent;
        background: $surface;
    }

    #settings-title {
        text-style: bold;
        padding-bottom: 1;
    }

    #settings-actions {
        height: 3;
        align: right middle;
        padding-top: 1;
    }

    #insight {
        height: 12;
        margin: 0 1 1 1;
        padding: 0 1;
        border: solid $accent;
        background: $surface;
        overflow-y: auto;
    }

    #placeholder {
        height: 1fr;
        padding: 2;
        color: $text-muted;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh_report", "Refresh"),
        Binding("a", "toggle_history", "History"),
        Binding("s", "open_settings", "Settings"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.current_report_id = "sofr"
        self.snapshots: dict[str, SeriesSnapshot] = {}
        self.ready_reports: set[str] = set()
        self.show_full_history = False
        self.loading = False
        self.calendar_result: CalendarResult | None = None
        self.market_summary: MarketSummary | None = None
        self.daily_briefing: str | None = None
        self.economy_history: list[EconomySnapshot] | None = None
        self.fear_greed: FearGreedSnapshot | None = None
        self.fear_greed_history: list[FearGreedSnapshot] | None = None
        self.settings = load_settings()

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="body"):
            with Vertical(id="nav-pane"):
                yield Label(APP_NAME, id="nav-title")
                yield Tree(APP_NAME, id="nav-tree")
            with Vertical(id="main-pane"):
                with Vertical(id="chart-pane"):
                    yield Label("30-Day Average SOFR", id="series-title")
                    yield Label("Loading SOFR from FRED…", id="series-stats")
                    yield PlotextPlot(id="series-chart")
                    yield Static("", id="placeholder")
                with Vertical(id="calendar-pane"):
                    yield Label("US Economic Calendar", id="calendar-title")
                    yield Label("Loading calendar…", id="calendar-meta")
                    yield DataTable(id="calendar-table", zebra_stripes=True, cursor_type="row")
                with Vertical(id="summary-pane"):
                    yield Label("Market Summary", id="summary-title")
                    yield Label("Loading summary…", id="summary-meta")
                    with VerticalScroll(id="summary-scroll"):
                        yield Label("Assessment", id="assessment-heading")
                        yield DataTable(id="assessment-table", zebra_stripes=True, cursor_type="row")
                        yield Label("Expected Equity Market Behavior", id="sector-heading")
                        yield DataTable(id="sector-table", zebra_stripes=True, cursor_type="row")
                        with Horizontal(id="grok-row"):
                            yield Input(
                                placeholder="Ask Grok about the assessment or a sector ETF…",
                                id="grok-question",
                            )
                            yield Button("Ask Grok", id="ask-grok", variant="primary")
                        yield Static(
                            "Grok answers appear here when a key is available.",
                            id="grok-answer",
                        )
                with Vertical(id="briefing-pane"):
                    yield Label("Daily Briefing", id="briefing-title")
                    yield Label("Loading briefing…", id="briefing-meta")
                    yield Static("Waiting for briefing data…", id="briefing-body")
                with Horizontal(id="about-pane"):
                    with VerticalScroll(id="about-art-pane"):
                        yield Static(load_hawk_ascii(), id="about-art", markup=False)
                    with VerticalScroll(id="about-copy-pane"):
                        yield Static(about_markup(), id="about-copy", markup=True)
                with Vertical(id="dashboard-pane"):
                    yield Label("Historical Economic Dashboard", id="dashboard-title")
                    yield Label("Loading snapshot history…", id="dashboard-meta")
                    with VerticalScroll(id="dashboard-scroll"):
                        yield Label("Overall score by evening snapshot", id="overall-heading")
                        yield PlotextPlot(id="overall-chart")
                        yield Label("Factor change versus previous snapshot", id="factor-heading")
                        yield PlotextPlot(id="factor-chart")
                        yield Label("Snapshot history", id="history-heading")
                        yield DataTable(id="dashboard-table", zebra_stripes=True, cursor_type="row")
                with Vertical(id="fear-greed-pane"):
                    yield Label("CNN Fear & Greed", id="fear-greed-title")
                    yield Label("Loading CNN Fear & Greed…", id="fear-greed-meta")
                    with VerticalScroll(id="fear-greed-scroll"):
                        yield Label("Index history", id="fear-greed-history-heading")
                        yield PlotextPlot(id="fear-greed-chart")
                        yield Label("Seven CNN components", id="fear-greed-components-heading")
                        yield PlotextPlot(id="fear-greed-components")
                        yield Label("Evening captures", id="fear-greed-captures-heading")
                        yield DataTable(id="fear-greed-table", zebra_stripes=True, cursor_type="row")
                yield Static("Waiting for SOFR data…", id="insight")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#placeholder", Static).display = False
        self.query_one("#calendar-pane", Vertical).display = False
        self.query_one("#summary-pane", Vertical).display = False
        self.query_one("#briefing-pane", Vertical).display = False
        self.query_one("#about-pane", Horizontal).display = False
        self.query_one("#dashboard-pane", Vertical).display = False
        self.query_one("#fear-greed-pane", Vertical).display = False
        table = self.query_one("#calendar-table", DataTable)
        table.add_columns("When", "Impact", "Event", "Actual", "Expected", "Previous", "Chart")
        assessment = self.query_one("#assessment-table", DataTable)
        assessment.add_columns("Factor", "Score", "Reading", "Why")
        sectors = self.query_one("#sector-table", DataTable)
        sectors.add_columns("ETF", "Sector", "Score", "Outlook", "Why")
        history_table = self.query_one("#dashboard-table", DataTable)
        history_table.add_columns("Date", "Overall", "Change", "Trend", "Captured")
        fear_greed_table = self.query_one("#fear-greed-table", DataTable)
        fear_greed_table.add_columns("Date", "Score", "Rating", "Prior close", "Captured")
        self._build_nav_tree()
        self.load_current_report()

    def _build_nav_tree(self) -> None:
        tree = self.query_one("#nav-tree", Tree)
        tree.show_root = False
        tree.root.expand()
        summary_node = tree.root.add("Summary", expand=True)
        summary_node.add_leaf("Market Summary", data=SUMMARY_ID)
        summary_node.add_leaf("Daily Briefing", data=BRIEFING_ID)
        reports_node = tree.root.add("Reports", expand=True)
        reports_by_id = {report.id: report for report in REPORTS}
        first_leaf = None
        for group_name, report_ids in REPORT_GROUPS:
            group_node = reports_node.add(group_name, expand=group_name == "Rates")
            for report_id in report_ids:
                report = reports_by_id[report_id]
                label = report.nav_label if report.available else f"{report.nav_label} · soon"
                leaf = group_node.add_leaf(label, data=report.id)
                if first_leaf is None:
                    first_leaf = leaf
        calendar_node = tree.root.add("Calendar", expand=True)
        calendar_node.add_leaf("Economic Calendar", data=CALENDAR_ID)
        history_node = tree.root.add("History", expand=True)
        history_node.add_leaf("Economic Dashboard", data=DASHBOARD_ID)
        history_node.add_leaf("CNN Fear Greed", data=FEAR_GREED_ID)
        about_node = tree.root.add("About", expand=True)
        about_node.add_leaf("About HawkEconomy", data=ABOUT_ID)
        if first_leaf is not None:
            tree.select_node(first_leaf)

    def current_report(self) -> ReportSpec:
        return report_by_id(self.current_report_id)

    @on(Tree.NodeSelected, "#nav-tree")
    def on_nav_selected(self, event: Tree.NodeSelected) -> None:
        node_id = event.node.data
        if not node_id:
            return
        if node_id == CALENDAR_ID:
            self.show_calendar()
            return
        if node_id == SUMMARY_ID:
            self.show_summary()
            return
        if node_id == BRIEFING_ID:
            self.show_briefing()
            return
        if node_id == ABOUT_ID:
            self.show_about()
            return
        if node_id == DASHBOARD_ID:
            self.show_dashboard()
            return
        if node_id == FEAR_GREED_ID:
            self.show_fear_greed()
            return
        self.show_report(str(node_id))

    def _hide_main_panes(self) -> None:
        self.query_one("#chart-pane", Vertical).display = False
        self.query_one("#calendar-pane", Vertical).display = False
        self.query_one("#summary-pane", Vertical).display = False
        self.query_one("#briefing-pane", Vertical).display = False
        self.query_one("#about-pane", Horizontal).display = False
        self.query_one("#dashboard-pane", Vertical).display = False
        self.query_one("#fear-greed-pane", Vertical).display = False

    def _show_about_pane(self) -> None:
        self._hide_main_panes()
        self.query_one("#about-pane", Horizontal).display = True

    def _show_briefing_pane(self) -> None:
        self._hide_main_panes()
        self.query_one("#briefing-pane", Vertical).display = True

    def _show_chart_pane(self) -> None:
        self._hide_main_panes()
        self.query_one("#chart-pane", Vertical).display = True

    def _show_calendar_pane(self) -> None:
        self._hide_main_panes()
        self.query_one("#calendar-pane", Vertical).display = True

    def _show_summary_pane(self) -> None:
        self._hide_main_panes()
        self.query_one("#summary-pane", Vertical).display = True

    def _show_dashboard_pane(self) -> None:
        self._hide_main_panes()
        self.query_one("#dashboard-pane", Vertical).display = True

    def _show_fear_greed_pane(self) -> None:
        self._hide_main_panes()
        self.query_one("#fear-greed-pane", Vertical).display = True

    def show_calendar(self) -> None:
        self.current_report_id = CALENDAR_ID
        self._show_calendar_pane()
        if self.calendar_result is None:
            self.query_one("#calendar-meta", Label).update("Loading calendar…")
            self.query_one("#insight", Static).update("Waiting for economic calendar…")
            self.load_calendar()
            return
        self.render_calendar()

    def show_summary(self) -> None:
        self.current_report_id = SUMMARY_ID
        self._show_summary_pane()
        if self.market_summary is None:
            self.query_one("#summary-meta", Label).update("Loading summary…")
            self.query_one("#insight", Static).update("Waiting for summary data…")
            self.load_summary()
            return
        self.render_summary()

    def show_briefing(self) -> None:
        self.current_report_id = BRIEFING_ID
        self._show_briefing_pane()
        if self.daily_briefing is None:
            self.query_one("#briefing-meta", Label).update("Loading briefing…")
            self.query_one("#insight", Static).update("Waiting for daily briefing…")
            self.load_briefing()
            return
        self.render_briefing()

    def show_about(self) -> None:
        self.current_report_id = ABOUT_ID
        self._show_about_pane()
        self.query_one("#insight", Static).update(
            "[b]About HawkEconomy[/b]  A terminal desk for US economic reports, "
            "the release calendar, market scores, and a daily briefing."
        )

    def show_dashboard(self) -> None:
        self.current_report_id = DASHBOARD_ID
        self._show_dashboard_pane()
        if self.economy_history is None:
            self.query_one("#dashboard-meta", Label).update("Loading snapshot history…")
            self.query_one("#insight", Static).update("Waiting for historical snapshots…")
            self.load_dashboard()
            return
        self.render_dashboard()

    def show_fear_greed(self) -> None:
        self.current_report_id = FEAR_GREED_ID
        self._show_fear_greed_pane()
        if self.fear_greed is None:
            self.query_one("#fear-greed-meta", Label).update("Loading CNN Fear & Greed…")
            self.query_one("#insight", Static).update("Waiting for CNN Fear & Greed…")
            self.load_fear_greed()
            return
        self.render_fear_greed()

    def show_report(self, report_id: str) -> None:
        report = report_by_id(report_id)
        self.current_report_id = report.id
        self._show_chart_pane()
        chart = self.query_one("#series-chart", PlotextPlot)
        placeholder = self.query_one("#placeholder", Static)
        insight = self.query_one("#insight", Static)
        title = self.query_one("#series-title", Label)
        stats = self.query_one("#series-stats", Label)

        title.update(report.title)
        if not report.available or not report.series_id:
            chart.display = False
            placeholder.display = True
            placeholder.update(
                f"{report.title} is queued for a later section.\n\n{report.summary}"
            )
            stats.update("Coming soon")
            insight.update(
                f"[b]{report.title}[/b]\nThis report is not wired up yet."
            )
            return

        chart.display = True
        placeholder.display = False
        if report.id not in self.snapshots:
            stats.update(f"Loading {report.title}…")
            insight.update(f"Waiting for {report.title} data…")
            self.load_current_report()
            return
        self.render_current_report()

    def action_refresh_report(self) -> None:
        if self.current_report_id == CALENDAR_ID:
            self.load_calendar(force_refresh=True)
            return
        if self.current_report_id == SUMMARY_ID:
            self.load_summary(force_refresh=True)
            return
        if self.current_report_id == BRIEFING_ID:
            self.load_briefing(force_refresh=True)
            return
        if self.current_report_id == ABOUT_ID:
            return
        if self.current_report_id == DASHBOARD_ID:
            self.load_dashboard(capture=True)
            return
        if self.current_report_id == FEAR_GREED_ID:
            self.load_fear_greed(force=True)
            return
        report = self.current_report()
        if report.available and report.series_id:
            self.load_current_report(force_refresh=True)

    def action_toggle_history(self) -> None:
        if self.current_report_id == FEAR_GREED_ID:
            if self.fear_greed is None:
                return
            self.show_full_history = not self.show_full_history
            self.render_fear_greed()
            return
        if self.current_report_id in {CALENDAR_ID, SUMMARY_ID, BRIEFING_ID, ABOUT_ID, DASHBOARD_ID}:
            return
        report = self.current_report()
        if report.id not in self.snapshots:
            return
        self.show_full_history = not self.show_full_history
        self.render_current_report()

    @work(exclusive=True)
    async def load_current_report(self, force_refresh: bool = False) -> None:
        if self.current_report_id in {
            CALENDAR_ID,
            SUMMARY_ID,
            BRIEFING_ID,
            ABOUT_ID,
            DASHBOARD_ID,
            FEAR_GREED_ID,
        }:
            return
        report = self.current_report()
        if not report.available or not report.series_id:
            return

        self.loading = True
        self.ready_reports.discard(report.id)
        stats = self.query_one("#series-stats", Label)
        insight = self.query_one("#insight", Static)
        stats.update(
            f"Refreshing {report.title}…"
            if force_refresh
            else f"Loading {report.title}…"
        )
        try:
            snapshot = await asyncio.to_thread(
                load_series, report.series_id, force_refresh
            )
        except FetchError as exc:
            self.loading = False
            stats.update(f"{report.title} download failed")
            insight.update(f"[b]Could not load {report.title}[/b]\n{exc}")
            return

        self.snapshots[report.id] = snapshot
        self.loading = False
        if self.current_report_id == report.id:
            self.render_current_report()
        self.ready_reports.add(report.id)

    @work(exclusive=True, group="calendar")
    async def load_calendar(self, force_refresh: bool = False) -> None:
        self.loading = True
        meta = self.query_one("#calendar-meta", Label)
        insight = self.query_one("#insight", Static)
        meta.update("Refreshing calendar…" if force_refresh else "Loading calendar…")
        try:
            result = await asyncio.to_thread(
                fetch_economic_calendar, 15, True, not force_refresh
            )
        except Exception as exc:  # noqa: BLE001
            self.loading = False
            meta.update("Calendar download failed")
            insight.update(f"[b]Could not load calendar[/b]\n{exc}")
            return

        self.calendar_result = result
        self.loading = False
        if self.current_report_id == CALENDAR_ID:
            self.render_calendar()

    @work(exclusive=True, group="summary")
    async def load_summary(self, force_refresh: bool = False) -> None:
        self.loading = True
        meta = self.query_one("#summary-meta", Label)
        insight = self.query_one("#insight", Static)
        meta.update("Refreshing summary…" if force_refresh else "Loading summary…")
        try:
            snapshots = await asyncio.to_thread(load_summary_snapshots)
            if force_refresh:
                for series_id in list(snapshots):
                    snapshots[series_id] = await asyncio.to_thread(
                        load_series, series_id, True
                    )
            summary = await asyncio.to_thread(build_market_summary, snapshots)
        except Exception as exc:  # noqa: BLE001
            self.loading = False
            meta.update("Summary load failed")
            insight.update(f"[b]Could not load summary[/b]\n{exc}")
            return

        self.market_summary = summary
        self.loading = False
        if self.current_report_id == SUMMARY_ID:
            self.render_summary()

    def render_summary(self) -> None:
        summary = self.market_summary
        if summary is None:
            return
        assessment = self.query_one("#assessment-table", DataTable)
        assessment.clear()
        for factor in summary.factors:
            assessment.add_row(
                factor.name,
                f"{factor.score}/10",
                factor.reading,
                factor.reason,
                key=factor.name,
            )
        sectors = self.query_one("#sector-table", DataTable)
        sectors.clear()
        for sector in summary.sectors:
            sectors.add_row(
                sector.symbol,
                sector.sector,
                f"{sector.score}/10",
                sector.outlook,
                sector.reason,
                key=sector.symbol,
            )
        key_source = self.settings.key_source()
        grok_label = (
            f"Grok key from {key_source}"
            if key_source != "none"
            else "Grok key not set"
        )
        self.query_one("#summary-title", Label).update("Market Summary")
        self.query_one("#summary-meta", Label).update(
            f"Overall {summary.overall}/10  |  10 = most favorable for US equities  |  {grok_label}"
        )
        self.query_one("#insight", Static).update(summary_briefing(summary))

    @work(exclusive=True, group="briefing")
    async def load_briefing(self, force_refresh: bool = False) -> None:
        self.loading = True
        meta = self.query_one("#briefing-meta", Label)
        insight = self.query_one("#insight", Static)
        meta.update("Refreshing briefing…" if force_refresh else "Loading briefing…")
        try:
            if self.calendar_result is None or force_refresh:
                self.calendar_result = await asyncio.to_thread(
                    fetch_economic_calendar, 15, True, not force_refresh
                )
            snapshots = await asyncio.to_thread(load_briefing_snapshots)
            if force_refresh:
                for series_id in list(snapshots):
                    snapshots[series_id] = await asyncio.to_thread(
                        load_series, series_id, True
                    )
            summary = self.market_summary
            if summary is None or force_refresh:
                summary_snaps = await asyncio.to_thread(load_summary_snapshots)
                summary = await asyncio.to_thread(build_market_summary, summary_snaps)
                self.market_summary = summary
            briefing = build_daily_briefing(summary, self.calendar_result, snapshots)
        except Exception as exc:  # noqa: BLE001
            self.loading = False
            meta.update("Briefing load failed")
            insight.update(f"[b]Could not load daily briefing[/b]\n{exc}")
            return

        self.daily_briefing = briefing
        self.loading = False
        if self.current_report_id == BRIEFING_ID:
            self.render_briefing()

    def render_briefing(self) -> None:
        if self.daily_briefing is None:
            return
        self.query_one("#briefing-title", Label).update("Daily Briefing")
        self.query_one("#briefing-meta", Label).update(
            "Summary scores, today's calendar, and the latest report prints"
        )
        self.query_one("#briefing-body", Static).update(self.daily_briefing)
        self.query_one("#insight", Static).update(
            "[b]Daily briefing[/b]  This note combines the market summary, "
            "the economic calendar, and the latest HawkEconomy releases."
        )

    @work(exclusive=True, group="dashboard")
    async def load_dashboard(self, capture: bool = False) -> None:
        self.loading = True
        meta = self.query_one("#dashboard-meta", Label)
        insight = self.query_one("#insight", Static)
        meta.update("Capturing today's snapshot…" if capture else "Loading snapshot history…")
        try:
            history = await asyncio.to_thread(load_snapshots)
            if capture or not history:
                await asyncio.to_thread(capture_snapshot, True)
                history = await asyncio.to_thread(load_snapshots)
                self.fear_greed = await asyncio.to_thread(load_fear_greed_latest)
                self.fear_greed_history = await asyncio.to_thread(load_fear_greed_snapshots)
        except Exception as exc:  # noqa: BLE001
            self.loading = False
            meta.update("Dashboard load failed")
            insight.update(f"[b]Could not load historical dashboard[/b]\n{exc}")
            return

        self.economy_history = history
        self.loading = False
        if self.current_report_id == DASHBOARD_ID:
            self.render_dashboard()

    def render_dashboard(self) -> None:
        history = self.economy_history or []
        self.query_one("#dashboard-title", Label).update("Historical Economic Dashboard")
        table = self.query_one("#dashboard-table", DataTable)
        table.clear()

        overall_chart = self.query_one("#overall-chart", PlotextPlot)
        factor_chart = self.query_one("#factor-chart", PlotextPlot)
        overall_plt = overall_chart.plt
        factor_plt = factor_chart.plt
        overall_plt.clf()
        factor_plt.clf()

        if not history:
            self.query_one("#dashboard-meta", Label).update(
                "No snapshots yet  |  press r to capture today  |  cron: ./snapshot.sh at 5:00 PM CT"
            )
            overall_plt.title("No overall-score history yet")
            factor_plt.title("No factor history yet")
            overall_chart.refresh()
            factor_chart.refresh()
            self.query_one("#insight", Static).update(dashboard_briefing(history))
            return

        latest = history[-1]
        change = overall_change(history)
        trend = trend_label(change)
        change_text = "n/a" if change is None else f"{change:+d}"
        self.query_one("#dashboard-meta", Label).update(
            f"{latest.date}  |  Overall {latest.overall}/10  |  {trend} ({change_text})  |  "
            f"{len(history)} snapshot{'s' if len(history) != 1 else ''}  |  10 = most favorable"
        )

        window = history[-30:]
        overall_plt.bar(
            [item.date[5:] for item in window],
            [item.overall for item in window],
            color="cyan",
        )
        overall_plt.title("Overall economy score by snapshot date")
        overall_plt.xlabel("Date")
        overall_plt.ylabel("Score 1-10")
        overall_plt.ylim(0, 10)
        overall_chart.refresh()

        short_names = {
            "Unemployment": "Jobs",
            "Inflation": "Infl",
            "Growth": "Growth",
            "Rates": "Rates",
            "Liquidity": "Liq",
            "Energy": "Energy",
            "Uncertainty": "Unc",
            "Debt": "Debt",
        }
        if change is None:
            labels = [short_names.get(factor.name, factor.name) for factor in latest.factors]
            values = [factor.score for factor in latest.factors]
            self.query_one("#factor-heading", Label).update(
                "Latest factor scores  |  higher is more favorable"
            )
            factor_plt.bar(labels, values, color="cyan")
            factor_plt.title("Current factor scores")
            factor_plt.ylabel("Score 1-10")
            factor_plt.ylim(0, 10)
        else:
            rows = factor_changes(history)
            labels = [short_names.get(name, name) for name, _, _, _ in rows]
            values = [delta for _, _, _, delta in rows]
            self.query_one("#factor-heading", Label).update(
                "Factor change versus previous snapshot  |  up = improving, down = getting worse"
            )
            factor_plt.bar(labels, values, color="cyan")
            factor_plt.title("Factor score change")
            factor_plt.ylabel("Change")
        factor_plt.xlabel("Factor")
        factor_chart.refresh()

        previous_overall = None
        for item in history:
            delta = None if previous_overall is None else item.overall - previous_overall
            table.add_row(
                item.date,
                f"{item.overall}/10",
                "—" if delta is None else f"{delta:+d}",
                "—" if delta is None else trend_label(delta),
                item.captured_at.replace("T", " "),
                key=item.date,
            )
            previous_overall = item.overall

        self.query_one("#insight", Static).update(dashboard_briefing(history))

    @work(exclusive=True, group="fear-greed")
    async def load_fear_greed(self, force: bool = False) -> None:
        self.loading = True
        meta = self.query_one("#fear-greed-meta", Label)
        insight = self.query_one("#insight", Static)
        meta.update(
            "Capturing CNN Fear & Greed…" if force else "Loading CNN Fear & Greed…"
        )
        try:
            snapshot = await asyncio.to_thread(load_or_capture_fear_greed, force)
            history = await asyncio.to_thread(load_fear_greed_snapshots)
        except Exception as exc:  # noqa: BLE001
            self.loading = False
            meta.update("CNN Fear & Greed load failed")
            insight.update(f"[b]Could not load CNN Fear & Greed[/b]\n{exc}")
            return

        self.fear_greed = snapshot
        self.fear_greed_history = history
        self.loading = False
        if self.current_report_id == FEAR_GREED_ID:
            self.render_fear_greed()

    def render_fear_greed(self) -> None:
        snapshot = self.fear_greed
        history = self.fear_greed_history or []
        self.query_one("#fear-greed-title", Label).update("CNN Fear & Greed")
        table = self.query_one("#fear-greed-table", DataTable)
        table.clear()

        index_chart = self.query_one("#fear-greed-chart", PlotextPlot)
        component_chart = self.query_one("#fear-greed-components", PlotextPlot)
        index_plt = index_chart.plt
        component_plt = component_chart.plt
        index_plt.clf()
        component_plt.clf()

        if snapshot is None:
            self.query_one("#fear-greed-meta", Label).update(
                "No CNN Fear & Greed reading yet  |  press r to capture  |  cron: ./snapshot.sh at 5:00 PM CT"
            )
            index_plt.title("No Fear & Greed history yet")
            component_plt.title("No component scores yet")
            index_chart.refresh()
            component_chart.refresh()
            self.query_one("#insight", Static).update(fear_greed_briefing(None))
            return

        years = None if self.show_full_history else FEAR_GREED_YEARS
        points = window_fear_greed_history(snapshot.history, years)
        history_label = (
            "full history" if self.show_full_history else f"last {FEAR_GREED_YEARS} years"
        )
        self.query_one("#fear-greed-meta", Label).update(
            f"{snapshot.score:.1f}  {rating_label(snapshot.rating)}  |  "
            f"prior close {snapshot.previous_close:.1f}  |  "
            f"1 week {snapshot.previous_1_week:.1f}  |  "
            f"1 month {snapshot.previous_1_month:.1f}  |  "
            f"{history_label}"
        )

        index_plt.date_form("Y-m-d")
        index_plt.plot(
            [item.date for item in points],
            [item.score for item in points],
            marker="braille",
            color="cyan",
        )
        index_plt.hline(50, color="gray")
        index_plt.title("CNN Fear & Greed Index")
        index_plt.xlabel("Date")
        index_plt.ylabel("0 fear  ·  100 greed")
        index_plt.ylim(0, 100)
        index_chart.refresh()

        short_names = {
            "Market momentum": "Mom",
            "Price strength": "Str",
            "Price breadth": "Brd",
            "Put/call options": "P/C",
            "Market volatility": "Vol",
            "Junk bond demand": "Junk",
            "Safe haven demand": "Haven",
        }
        if snapshot.components:
            component_plt.bar(
                [short_names.get(item.name, item.name) for item in snapshot.components],
                [item.score for item in snapshot.components],
                color="cyan",
            )
        component_plt.title("CNN Fear & Greed components")
        component_plt.xlabel("Component")
        component_plt.ylabel("Score")
        component_plt.ylim(0, 100)
        component_chart.refresh()

        for item in history:
            table.add_row(
                item.date,
                f"{item.score:.1f}",
                rating_label(item.rating),
                f"{item.previous_close:.1f}",
                item.captured_at.replace("T", " "),
                key=item.date,
            )

        self.query_one("#insight", Static).update(fear_greed_briefing(snapshot))

    def open_linked_report(self, report_id: str) -> None:
        tree = self.query_one("#nav-tree", Tree)

        def walk(node) -> bool:
            if node.data == report_id:
                tree.select_node(node)
                return True
            return any(walk(child) for child in node.children)

        if not walk(tree.root):
            self.show_report(report_id)

    @on(DataTable.RowSelected, "#calendar-table")
    def on_calendar_row_selected(self, event: DataTable.RowSelected) -> None:
        if self.calendar_result is None or event.cursor_row is None:
            return
        index = event.cursor_row
        if index < 0 or index >= len(self.calendar_result.events):
            return
        report_id = matching_report_id(self.calendar_result.events[index].title)
        if report_id:
            self.open_linked_report(report_id)

    def action_open_settings(self) -> None:
        self.push_screen(SettingsScreen(self.settings), self._on_settings_closed)

    def _on_settings_closed(self, settings: Settings | None) -> None:
        if settings is None:
            return
        self.settings = settings
        save_settings(settings)
        if self.current_report_id == SUMMARY_ID and self.market_summary is not None:
            self.render_summary()

    @on(Button.Pressed, "#ask-grok")
    def on_ask_grok(self, event: Button.Pressed) -> None:
        self.ask_grok_question()

    @on(Input.Submitted, "#grok-question")
    def on_grok_submitted(self, event: Input.Submitted) -> None:
        self.ask_grok_question()

    def ask_grok_question(self) -> None:
        if self.market_summary is None:
            self.query_one("#grok-answer", Static).update("Load the summary before asking Grok.")
            return
        question = self.query_one("#grok-question", Input).value.strip() or DEFAULT_GROK_QUESTION
        self.query_one("#grok-answer", Static).update("Asking Grok…")
        self.run_grok_question(question)

    @work(exclusive=True, group="grok")
    async def run_grok_question(self, question: str) -> None:
        summary = self.market_summary
        if summary is None:
            return
        try:
            answer = await asyncio.to_thread(
                ask_grok,
                self.settings,
                question,
                summary_context(summary),
            )
        except GrokError as exc:
            if self.current_report_id == SUMMARY_ID:
                self.query_one("#grok-answer", Static).update(str(exc))
            return
        if self.current_report_id == SUMMARY_ID:
            self.query_one("#grok-answer", Static).update(answer)

    def _impact_style(self, impact: str) -> str:
        if impact == "High":
            return "#f07178 bold"
        if impact == "Medium":
            return "#e6b450"
        return "#8aa0bb"

    def render_calendar(self) -> None:
        result = self.calendar_result
        if result is None:
            return
        table = self.query_one("#calendar-table", DataTable)
        table.clear()
        for index, event in enumerate(result.events):
            table.add_row(
                format_event_when(event.when),
                Text(event.impact, style=self._impact_style(event.impact)),
                event.title,
                event.actual or "—",
                event.forecast or "—",
                event.previous or "—",
                matching_report_label(event.title),
                key=f"{event.when.isoformat()}-{index}",
            )
        parts = [
            f"{len(result.events)} important US events",
            f"next {result.horizon_days} days",
            f"source: {result.source}",
            "times in CT",
            "select a linked row to open its chart",
        ]
        if result.error:
            parts.append(f"note: {result.error}")
        self.query_one("#calendar-title", Label).update("US Economic Calendar")
        self.query_one("#calendar-meta", Label).update("  |  ".join(parts))
        if result.error and not result.events:
            self.query_one("#insight", Static).update(
                f"[b]Could not load calendar[/b]\n{result.error}"
            )
            return
        self.query_one("#insight", Static).update(build_calendar_briefing(result))

    def render_current_report(self) -> None:
        report = self.current_report()
        snapshot = self.snapshots.get(report.id)
        if snapshot is None or not report.series_id:
            return

        config = series_by_id(report.series_id)
        years = None if self.show_full_history else config.default_years
        display = display_observations(config, snapshot.observations)
        if not display:
            self.query_one("#series-stats", Label).update(
                f"{report.title} does not have enough history to chart yet"
            )
            return
        observations = window_observations(display, years)
        latest = display[-1]
        cache_label = "cache" if snapshot.meta.from_cache else "live"
        if snapshot.meta.stale:
            cache_label = "stale cache"
        history_label = (
            "full history" if self.show_full_history else f"last {config.default_years} years"
        )
        if config.frequency == "monthly":
            latest_label = latest.date.strftime("%b %Y")
        elif config.frequency == "quarterly":
            latest_label = quarter_label(latest.date)
        elif config.frequency == "annual":
            latest_label = str(latest.date.year)
        else:
            latest_label = latest.date.isoformat()

        self.query_one("#series-title", Label).update(snapshot.meta.title)
        warning = f"  |  {snapshot.meta.warning}" if snapshot.meta.warning else ""
        stats_line = (
            f"{format_value(config, latest.value)} on {latest_label}  |  "
            f"next update {snapshot.meta.next_update_date} "
            f"{snapshot.meta.next_update_time}  |  {cache_label}  |  "
            f"{history_label}{warning}"
        )
        ema_window: list = []
        if config.series_id in EMA_SERIES:
            ema_window = window_observations(ema_observations(display), years)
            if ema_window:
                stats_line = (
                    f"{format_value(config, latest.value)} on {latest_label}  |  "
                    f"50 EMA {format_value(config, ema_window[-1].value)}  |  "
                    f"next update {snapshot.meta.next_update_date} "
                    f"{snapshot.meta.next_update_time}  |  {cache_label}  |  "
                    f"{history_label}{warning}"
                )
        self.query_one("#series-stats", Label).update(stats_line)

        chart = self.query_one("#series-chart", PlotextPlot)
        plt = chart.plt
        plt.clf()
        plt.date_form("Y-m-d")
        if config.units == "number":
            scale, ylabel = 1000.0, "Thousands"
        elif config.units == "billions":
            peak = max(abs(item.value) for item in observations)
            if peak >= 1000:
                scale, ylabel = 1000.0, "Trillions"
            else:
                scale, ylabel = 1.0, "Billions"
        elif config.units == "millions":
            peak = max(abs(item.value) for item in observations)
            if peak >= 1_000_000:
                scale, ylabel = 1_000_000.0, "Trillions"
            else:
                scale, ylabel = 1000.0, "Billions"
        elif config.units == "cases":
            scale, ylabel = 1000.0, "Thousands"
        elif config.units == "people":
            scale, ylabel = 1_000_000.0, "Millions"
        else:
            scale, ylabel = 1.0, config.chart_ylabel
        plt.plot(
            [item.date.isoformat() for item in observations],
            [item.value / scale for item in observations],
            marker="braille",
            color="cyan",
            label=(
                "10Y yield"
                if config.series_id == "DGS10"
                else "10Y-3Y spread"
                if config.series_id == "T10Y3Y"
                else None
            ),
        )
        if ema_window:
            plt.plot(
                [item.date.isoformat() for item in ema_window],
                [item.value / scale for item in ema_window],
                marker="braille",
                color="yellow",
                label="50 EMA",
            )
        if config.series_id == "T10Y3Y":
            plt.hline(0, color="gray")
        plt.title(f"{config.title} ({ylabel})")
        plt.xlabel("Date")
        plt.ylabel(ylabel)
        chart.refresh()

        if report.id == "sofr":
            briefing = build_sofr_briefing(snapshot)
        elif config.series_id in RATE_SERIES:
            briefing = build_rates_briefing(snapshot)
        elif config.transform == "yoy":
            briefing = build_inflation_briefing(snapshot)
        elif config.series_id in {"A191RL1Q225SBEA", "GDPC1", "GFDEBTN", "GFDEGDQ188S"}:
            briefing = build_fiscal_briefing(snapshot)
        elif config.series_id in ENERGY_SERIES:
            briefing = build_energy_briefing(snapshot)
        elif config.series_id in LIQUIDITY_SERIES:
            briefing = build_liquidity_briefing(snapshot)
        elif config.series_id in UNCERTAINTY_SERIES:
            briefing = build_uncertainty_briefing(snapshot)
        elif config.series_id in VOLATILITY_SERIES:
            briefing = build_volatility_briefing(snapshot)
        else:
            briefing = build_labor_briefing(snapshot)
        self.query_one("#insight", Static).update(briefing)


class SettingsScreen(ModalScreen[Settings | None]):
    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=True),
    ]

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    def compose(self) -> ComposeResult:
        source = self._settings.key_source()
        with Vertical(id="settings-dialog"):
            yield Label("Settings", id="settings-title")
            yield Static(
                "Grok uses a saved key first, then the XAI_API_KEY environment variable.",
            )
            yield Label("Grok API key")
            yield Input(
                placeholder="Paste a key, or leave blank to keep the current source",
                password=True,
                id="grok-key-input",
            )
            yield Label("Grok model")
            yield Input(
                value=self._settings.grok_model,
                placeholder="grok-4.7",
                id="grok-model-input",
            )
            yield Static(f"Current key source: {source}")
            with Horizontal(id="settings-actions"):
                yield Button("Cancel", id="settings-cancel")
                yield Button("Save", id="settings-save", variant="primary")

    @on(Button.Pressed, "#settings-cancel")
    def cancel_pressed(self) -> None:
        self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed, "#settings-save")
    def save_pressed(self) -> None:
        typed_key = self.query_one("#grok-key-input", Input).value.strip()
        model = (
            self.query_one("#grok-model-input", Input).value.strip()
            or self._settings.grok_model
        )
        self.dismiss(
            Settings(
                grok_api_key=typed_key or self._settings.grok_api_key,
                grok_model=model,
            )
        )
