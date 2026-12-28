from pathlib import Path

import flet as ft

from flet_ui.schedule import schedule_ui
from flet_ui.widgets.layout import (
    CAPTION_SIZE,
    LABEL_SIZE,
    primary_actions_row,
    section_title,
    side_log_layout,
)
from flet_ui.widgets.log_panel import clear_log, make_buffered_log_sink, make_log_field
from workers.concat_worker import ConcatWorker

TASK_NAME = "Manga Joiner"


def _ensure_zip_suffix(path: str) -> str:
    cleaned = path.strip()
    if cleaned and not cleaned.lower().endswith(".zip"):
        return f"{cleaned}.zip"
    return cleaned


def build_concat_tab(state) -> ft.Column:
    log = make_log_field()
    archive_list = ft.ListView(spacing=2, height=240)
    empty_hint = ft.Text(
        "Add ZIP archives. Top of the list is processed first.",
        size=CAPTION_SIZE,
        italic=True,
        color=ft.Colors.ON_SURFACE_VARIANT,
    )
    count_label = ft.Text("0 archive(s)", size=CAPTION_SIZE)
    output_field = ft.TextField(
        value=state.settings.concat_output_path or "",
        hint_text="Output ZIP path…",
        expand=True,
        text_size=LABEL_SIZE,
        dense=True,
    )
    progress = ft.ProgressBar(value=0, expand=True)
    status = ft.Text("Idle", size=LABEL_SIZE)
    add_btn = ft.OutlinedButton("Add archives", icon=ft.Icons.ADD)
    clear_btn = ft.TextButton("Clear list", style=ft.ButtonStyle(text_style=ft.TextStyle(size=12)))
    concat_btn = ft.FilledButton("Concat", icon=ft.Icons.UNARCHIVE_OUTLINED)
    browse_btn = ft.OutlinedButton("Browse", icon=ft.Icons.SAVE_OUTLINED)
    paths: list[str] = []
    running = {"value": False}

    def refresh_count() -> None:
        count_label.value = f"{len(paths)} archive(s)"
        concat_btn.disabled = running["value"] or len(paths) == 0 or state.busy.is_busy()
        add_btn.disabled = running["value"]
        clear_btn.disabled = running["value"] or len(paths) == 0
        browse_btn.disabled = running["value"]

    def refresh_list() -> None:
        archive_list.controls.clear()
        if not paths:
            archive_list.controls.append(empty_hint)
        else:
            last_index = len(paths) - 1
            for index, path in enumerate(paths):

                def move_up(_e, i=index):
                    if running["value"] or i <= 0:
                        return
                    paths[i - 1], paths[i] = paths[i], paths[i - 1]
                    refresh_list()

                def move_down(_e, i=index):
                    if running["value"] or i >= len(paths) - 1:
                        return
                    paths[i + 1], paths[i] = paths[i], paths[i + 1]
                    refresh_list()

                def remove_click(_e, i=index):
                    if running["value"]:
                        return
                    if 0 <= i < len(paths):
                        paths.pop(i)
                        refresh_list()

                archive_list.controls.append(
                    ft.Row(
                        [
                            ft.Text(f"{index + 1}.", size=12, width=28),
                            ft.Text(path, size=12, expand=True),
                            ft.IconButton(
                                ft.Icons.ARROW_UPWARD,
                                tooltip="Move up",
                                disabled=running["value"] or index == 0,
                                on_click=move_up,
                            ),
                            ft.IconButton(
                                ft.Icons.ARROW_DOWNWARD,
                                tooltip="Move down",
                                disabled=running["value"] or index == last_index,
                                on_click=move_down,
                            ),
                            ft.IconButton(
                                ft.Icons.CLOSE,
                                tooltip="Remove",
                                disabled=running["value"],
                                on_click=remove_click,
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=4,
                    )
                )
        refresh_count()
        state.page.update()

    def add_archives(_e):
        if running["value"] or state.warn_busy():
            return

        def on_picked(selected: list[str]) -> None:
            added = 0
            for path in selected:
                if path and path not in paths:
                    paths.append(path)
                    added += 1
            if selected:
                state.persist_path("concat_input_dir", str(Path(selected[0]).parent))
            if added:
                refresh_list()
            elif selected:
                state.show_snackbar("Those archives are already in the list.")
            else:
                state.page.update()

        start = state.settings.concat_input_dir or ""
        state.pick_zip_files(on_picked, initial_directory=start)

    def clear_list(_e):
        if running["value"]:
            return
        paths.clear()
        refresh_list()

    def browse_output(_e):
        if running["value"]:
            return
        current = _ensure_zip_suffix(output_field.value or "")
        initial_dir = ""
        file_name = "output.zip"
        if current:
            current_path = Path(current)
            initial_dir = str(current_path.parent) if current_path.parent != Path() else ""
            file_name = current_path.name or "output.zip"
        elif state.settings.concat_input_dir:
            initial_dir = state.settings.concat_input_dir

        def on_saved(path: str) -> None:
            output_field.value = _ensure_zip_suffix(path)
            state.persist_path("concat_output_path", output_field.value)
            state.page.update()

        state.save_zip_file(on_saved, initial_directory=initial_dir or None, file_name=file_name)

    def set_running(is_running: bool) -> None:
        running["value"] = is_running
        output_field.disabled = is_running
        browse_btn.disabled = is_running
        refresh_list()

    def clear_output(_e):
        clear_log(log)
        state.page.update()

    def run_concat(_e):
        if state.warn_busy():
            return
        if not paths:
            state.show_snackbar("Add at least one ZIP archive.")
            return
        output = _ensure_zip_suffix(output_field.value or "")
        if not output:
            state.show_snackbar("Set an output ZIP path.")
            return
        output_field.value = output
        state.persist_path("concat_output_path", output)
        clear_log(log)
        progress.value = 0
        status.value = "Concatenating…"
        set_running(True)

        worker = ConcatWorker(list(paths), output)
        append_line, _, drain_log = make_buffered_log_sink(state.page, log)

        def on_result(line: str) -> None:
            append_line(line)

        def on_count(done: int, total: int) -> None:
            def upd() -> None:
                progress.value = done / total if total else 0
                status.value = f"Processed {done}/{total}"
                state.page.update()

            schedule_ui(state.page, upd)

        def on_finished() -> None:
            def done_ui() -> None:
                drain_log()
                set_running(False)
                state.end_task()
                if worker.error:
                    status.value = "Failed"
                    progress.value = 0
                    state.show_snackbar(worker.error)
                else:
                    status.value = f"Wrote {worker.count} image(s)"
                    progress.value = 1
                    state.show_snackbar(f"Concatenated {worker.count} image(s).")
                state.page.update()

            schedule_ui(state.page, done_ui)

        state.begin_task(worker, TASK_NAME)
        worker.start(on_result=on_result, on_count=on_count, on_finished=on_finished)

    add_btn.on_click = add_archives
    clear_btn.on_click = clear_list
    concat_btn.on_click = run_concat
    browse_btn.on_click = browse_output
    refresh_list()

    output_row = ft.Row(
        [
            ft.Text("Output", size=LABEL_SIZE, width=80, weight=ft.FontWeight.W_500),
            output_field,
            browse_btn,
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=10,
    )

    body = side_log_layout(
        state.page,
        [
            primary_actions_row(add_btn, clear_btn, concat_btn),
            section_title("Archive order (top to bottom)"),
            count_label,
            archive_list,
            output_row,
            ft.Row([status, progress], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ],
        log,
        title="Log",
        on_clear=clear_output,
    )

    return ft.Column([body], expand=True)
