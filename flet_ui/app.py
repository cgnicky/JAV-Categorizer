"""Flet desktop application shell."""

from dataclasses import dataclass
from typing import Callable

import flet as ft

from flet_ui.state import AppState
from flet_ui.tabs.actor import build_actor_tab
from flet_ui.tabs.classifier import build_classifier_tab
from flet_ui.tabs.concat import build_concat_tab
from flet_ui.tabs.fixer import build_fixer_tab
from flet_ui.tabs.query import build_query_tab
from flet_ui.tabs.updater import build_updater_tab
from flet_ui.theme import CONTENT_PADDING, build_theme_menu, configure_page_theme


@dataclass(frozen=True)
class Destination:
    title: str
    description: str
    icon: str
    icon_selected: str
    builder: Callable


DESTINATIONS: tuple[Destination, ...] = (
    Destination(
        "Classifier",
        "Sort media into folders using the catalog",
        ft.Icons.FOLDER_OUTLINED,
        ft.Icons.FOLDER,
        build_classifier_tab,
    ),
    Destination(
        "Media Query",
        "Search titles and actors in the database",
        ft.Icons.SEARCH_OUTLINED,
        ft.Icons.SEARCH,
        build_query_tab,
    ),
    Destination(
        "DB Updater",
        "Queue folders to refresh the SQLite catalog",
        ft.Icons.STORAGE_OUTLINED,
        ft.Icons.STORAGE,
        build_updater_tab,
    ),
    Destination(
        "Filename Fixer",
        "Preview and apply filename corrections",
        ft.Icons.DRIVE_FILE_RENAME_OUTLINE_OUTLINED,
        ft.Icons.DRIVE_FILE_RENAME_OUTLINE,
        build_fixer_tab,
    ),
    Destination(
        "Actor Search",
        "Group files by actor and move selected",
        ft.Icons.PEOPLE_OUTLINE_OUTLINED,
        ft.Icons.PEOPLE,
        build_actor_tab,
    ),
    Destination(
        "Manga Joiner",
        "Join ZIP archives of images into one ZIP",
        ft.Icons.UNARCHIVE_OUTLINED,
        ft.Icons.UNARCHIVE,
        build_concat_tab,
    ),
)


def _page_header(
    title: ft.Text,
    subtitle: ft.Text,
    status_chip: ft.Container,
    theme_menu: ft.PopupMenuButton,
) -> ft.Container:
    return ft.Container(
        content=ft.Row(
            [
                ft.Column(
                    [title, subtitle],
                    spacing=2,
                    expand=True,
                ),
                status_chip,
                theme_menu,
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.padding.symmetric(horizontal=CONTENT_PADDING, vertical=14),
        border=ft.border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
    )


def main(page: ft.Page) -> None:
    page.title = "JAV Tool"
    page.window.width = 1120
    page.window.height = 740
    page.window.min_width = 880
    page.window.min_height = 600
    page.padding = 0

    configure_page_theme(page)

    state = AppState(page)

    header_title = ft.Text(size=20, weight=ft.FontWeight.W_600)
    header_subtitle = ft.Text(size=13, color=ft.Colors.ON_SURFACE_VARIANT)
    busy_progress = ft.ProgressBar(width=72, height=3, visible=False)
    busy_label = ft.Text("Ready", size=12, weight=ft.FontWeight.W_500)
    status_chip = ft.Container(
        content=ft.Row([busy_progress, busy_label], spacing=10, tight=True),
        padding=ft.padding.symmetric(horizontal=12, vertical=8),
        border_radius=20,
        bgcolor=ft.Colors.with_opacity(0.06, ft.Colors.PRIMARY),
        border=ft.border.all(1, ft.Colors.OUTLINE_VARIANT),
    )
    theme_menu = build_theme_menu(state)

    state.attach_status_ui(busy_label, busy_progress)

    tab_views = [dest.builder(state) for dest in DESTINATIONS]
    content_area = ft.Container(
        content=tab_views[0],
        expand=True,
        padding=ft.padding.all(CONTENT_PADDING),
    )

    def sync_header(idx: int) -> None:
        dest = DESTINATIONS[idx]
        header_title.value = dest.title
        header_subtitle.value = dest.description

    def on_nav_change(e: ft.ControlEvent) -> None:
        idx = int(e.control.selected_index)
        if idx < 0 or idx >= len(tab_views):
            return
        content_area.content = tab_views[idx]
        sync_header(idx)
        page.update()

    rail = ft.NavigationRail(
        selected_index=0,
        label_type=ft.NavigationRailLabelType.ALL,
        min_width=72,
        min_extended_width=160,
        extended=False,
        bgcolor=ft.Colors.SURFACE,
        indicator_color=ft.Colors.with_opacity(0.12, ft.Colors.PRIMARY),
        destinations=[
            ft.NavigationRailDestination(
                icon=dest.icon,
                selected_icon=dest.icon_selected,
                label=dest.title,
            )
            for dest in DESTINATIONS
        ],
        on_change=on_nav_change,
    )

    sync_header(0)

    page.add(
        ft.Row(
            [
                rail,
                ft.VerticalDivider(width=1, color=ft.Colors.OUTLINE_VARIANT),
                ft.Column(
                    [
                        _page_header(header_title, header_subtitle, status_chip, theme_menu),
                        content_area,
                    ],
                    expand=True,
                    spacing=0,
                ),
            ],
            expand=True,
            spacing=0,
        )
    )
    page.update()
