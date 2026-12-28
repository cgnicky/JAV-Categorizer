import flet as ft

from flet_ui.schedule import schedule_ui
from flet_ui.widgets.layout import LABEL_SIZE, side_log_layout, surface_card
from flet_ui.widgets.log_panel import clear_log, make_buffered_log_sink, make_log_field
from workers.query_worker import JavQuery

TASK_NAME = "Media Query"


def _result_chip(text: ft.Text) -> ft.Container:
    return ft.Container(
        content=text,
        padding=ft.padding.symmetric(horizontal=10, vertical=4),
        border_radius=12,
        bgcolor=ft.Colors.with_opacity(0.08, ft.Colors.PRIMARY),
    )


def build_query_tab(state) -> ft.Column:
    keywords = ft.TextField(
        hint_text="Title or code…",
        expand=True,
        text_size=LABEL_SIZE,
        dense=True,
    )
    record_count = ft.Text("0 results", size=11, weight=ft.FontWeight.W_500)
    record_chip = _result_chip(record_count)
    results = make_log_field()
    search_btn = ft.FilledButton("Search", icon=ft.Icons.SEARCH)
    search_type = ft.SegmentedButton(
        selected={"label"},
        segments=[
            ft.Segment(value="label", label=ft.Text("Title")),
            ft.Segment(value="actor", label=ft.Text("Actor")),
        ],
    )

    def current_search_type() -> str | None:
        if not search_type.selected:
            return None
        return next(iter(search_type.selected))

    def clear_results(_e):
        clear_log(results)
        record_count.value = "0 results"
        state.page.update()

    def run_query(_e):
        if state.warn_busy():
            return
        st = current_search_type()
        if not st:
            state.show_info("Error!", "No type selected.")
            return
        clear_log(results)
        record_count.value = "0 results"
        search_btn.disabled = True
        state.page.update()

        worker = JavQuery(keywords.value or "", st)
        append_line, _, drain_log = make_buffered_log_sink(state.page, results)

        def on_result(line: str) -> None:
            append_line(line)

        def on_count(count: int) -> None:
            schedule_ui(
                state.page,
                lambda c=count: (setattr(record_count, "value", f"{c} results"), state.page.update()),
            )

        def on_finished() -> None:
            schedule_ui(
                state.page,
                lambda: (
                    drain_log(),
                    setattr(search_btn, "disabled", False),
                    state.end_task(),
                    state.page.update(),
                ),
            )

        state.begin_task(worker, TASK_NAME)
        worker.start(on_result=on_result, on_count=on_count, on_finished=on_finished)

    search_btn.on_click = run_query

    search_card = surface_card(
        ft.Column(
            [
                ft.Row(
                    [
                        search_type,
                        keywords,
                        search_btn,
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=10,
                ),
            ],
            spacing=8,
        ),
        expand=False,
        padding=16,
    )

    body = side_log_layout(
        state.page,
        [search_card],
        results,
        title="Results",
        work_flex=3,
        log_flex=5,
        header_trailing=[record_chip],
        on_clear=clear_results,
    )

    return ft.Column([body], expand=True)
