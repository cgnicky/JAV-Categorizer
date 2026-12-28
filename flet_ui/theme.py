import flet as ft

from core.settings import UI_THEME_CHOICES

THEME_SEED = "#2F5D8C"
CARD_RADIUS = 12
CONTENT_PADDING = 16


def configure_page_theme(page: ft.Page) -> None:
    page.theme = ft.Theme(color_scheme_seed=THEME_SEED, use_material3=True)


def panel_bgcolor() -> str:
    """Subtle panel fill for console / nested surfaces."""
    return ft.Colors.with_opacity(0.04, ft.Colors.ON_SURFACE)


def theme_mode_for_setting(value: str) -> ft.ThemeMode:
    key = (value or "system").lower()
    if key == "light":
        return ft.ThemeMode.LIGHT
    if key == "dark":
        return ft.ThemeMode.DARK
    return ft.ThemeMode.SYSTEM


def _theme_icon(value: str) -> str:
    key = (value or "system").lower()
    if key == "light":
        return ft.Icons.LIGHT_MODE_OUTLINED
    if key == "dark":
        return ft.Icons.DARK_MODE_OUTLINED
    return ft.Icons.BRIGHTNESS_AUTO_OUTLINED


def build_theme_menu(state) -> ft.PopupMenuButton:
    current = state.settings.ui_theme if state.settings.ui_theme in UI_THEME_CHOICES else "system"

    def pick(theme: str):
        def handler(_e: ft.ControlEvent) -> None:
            state.set_ui_theme(theme)

        return handler

    return ft.PopupMenuButton(
        icon=_theme_icon(current),
        tooltip="Theme",
        items=[
            ft.PopupMenuItem(
                content=ft.Row([ft.Icon(ft.Icons.LIGHT_MODE_OUTLINED, size=18), ft.Text("Light")]),
                on_click=pick("light"),
            ),
            ft.PopupMenuItem(
                content=ft.Row([ft.Icon(ft.Icons.DARK_MODE_OUTLINED, size=18), ft.Text("Dark")]),
                on_click=pick("dark"),
            ),
            ft.PopupMenuItem(
                content=ft.Row([ft.Icon(ft.Icons.BRIGHTNESS_AUTO_OUTLINED, size=18), ft.Text("System")]),
                on_click=pick("system"),
            ),
        ],
    )
