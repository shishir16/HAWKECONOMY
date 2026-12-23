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
from fred_desk.fiscal import build_fiscal_briefing, quarter_label
from fred_desk.fred import FetchError, SeriesSnapshot, load_series
from fred_desk.grok import GrokError, ask_grok
from fred_desk.inflation import build_inflation_briefing, display_observations
from fred_desk.labor import build_labor_briefing, format_value, window_observations
from fred_desk.rates import RATE_SERIES, build_rates_briefing
from fred_desk.reports import REPORT_GROUPS, REPORTS, ReportSpec, report_by_id
from fred_desk.series import series_by_id
from fred_desk.settings import Settings, load_settings, save_settings
from fred_desk.sofr import build_sofr_briefing
from fred_desk.summary import (
    MarketSummary,
    build_market_summary,
    load_summary_snapshots,
    summary_briefing,
    summary_context,
)
from fred_desk.uncertainty import UNCERTAINTY_SERIES, build_uncertainty_briefing

CALENDAR_ID = "economic-calendar"
SUMMARY_ID = "market-summary"
BRIEFING_ID = "daily-briefing"
ABOUT_ID = "about"
DEFAULT_GROK_QUESTION = (
    "Using these HawkEconomy readings, assess whether conditions are favorable "
    "for US equities and which sector SPDRs look most and least supported."
)


class FredDeskApp(App[None]):
    TITLE = APP_NAME
    SUB_TITLE = "Economic reports, calendar, summary, and briefing"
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

    #chart-pane, #calendar-pane, #summary-pane, #briefing-pane, #about-pane {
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

    #series-title, #calendar-title, #summary-title, #briefing-title {
        padding: 1 0 0 0;
        text-style: bold;
    }

    #series-stats, #calendar-meta, #summary-meta, #briefing-meta {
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

    #summary-scroll {
        height: 1fr;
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
                yield Static("Waiting for SOFR data…", id="insight")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#placeholder", Static).display = False
        self.query_one("#calendar-pane", Vertical).display = False
        self.query_one("#summary-pane", Vertical).display = False
        self.query_one("#briefing-pane", Vertical).display = False
        self.query_one("#about-pane", Horizontal).display = False
        table = self.query_one("#calendar-table", DataTable)
        table.add_columns("When", "Impact", "Event", "Actual", "Expected", "Previous", "Chart")
        assessment = self.query_one("#assessment-table", DataTable)
        assessment.add_columns("Factor", "Score", "Reading", "Why")
        sectors = self.query_one("#sector-table", DataTable)
        sectors.add_columns("ETF", "Sector", "Score", "Outlook", "Why")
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
        self.show_report(str(node_id))

    def _hide_main_panes(self) -> None:
        self.query_one("#chart-pane", Vertical).display = False
        self.query_one("#calendar-pane", Vertical).display = False
        self.query_one("#summary-pane", Vertical).display = False
        self.query_one("#briefing-pane", Vertical).display = False
        self.query_one("#about-pane", Horizontal).display = False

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
        report = self.current_report()
        if report.available and report.series_id:
            self.load_current_report(force_refresh=True)

    def action_toggle_history(self) -> None:
        if self.current_report_id in {CALENDAR_ID, SUMMARY_ID, BRIEFING_ID, ABOUT_ID}:
            return
        report = self.current_report()
        if report.id not in self.snapshots:
            return
        self.show_full_history = not self.show_full_history
        self.render_current_report()

    @work(exclusive=True)
    async def load_current_report(self, force_refresh: bool = False) -> None:
        if self.current_report_id in {CALENDAR_ID, SUMMARY_ID, BRIEFING_ID, ABOUT_ID}:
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
        self.query_one("#series-stats", Label).update(
            f"{format_value(config, latest.value)} on {latest_label}  |  "
            f"next update {snapshot.meta.next_update_date} "
            f"{snapshot.meta.next_update_time}  |  {cache_label}  |  "
            f"{history_label}{warning}"
        )

        chart = self.query_one("#series-chart", PlotextPlot)
        plt = chart.plt
        plt.clf()
        plt.date_form("Y-m-d")
        if config.units == "number":
            scale, ylabel = 1000.0, "Thousands"
        elif config.units == "billions":
            scale, ylabel = 1000.0, "Trillions"
        elif config.units == "millions":
            scale, ylabel = 1_000_000.0, "Trillions"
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
        )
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
        elif config.series_id in UNCERTAINTY_SERIES:
            briefing = build_uncertainty_briefing(snapshot)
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
