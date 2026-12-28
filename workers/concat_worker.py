from collections.abc import Callable
from pathlib import Path

from core.archive_concat import concat_archives
from workers.task_runner import BackgroundTask


class ConcatWorker(BackgroundTask):
    def __init__(self, zip_paths: list[str | Path], output_path: str | Path):
        super().__init__()
        self.zip_paths = [Path(path) for path in zip_paths]
        self.output_path = Path(output_path)
        self.error: str | None = None
        self.count = 0
        self.on_result: Callable[[str], None] | None = None
        self.on_count: Callable[[int, int], None] | None = None
        self.on_finished: Callable[[], None] | None = None

    def start(
        self,
        on_result: Callable[[str], None],
        on_count: Callable[[int, int], None] | None = None,
        on_finished: Callable[[], None] | None = None,
    ) -> None:
        self.on_result = on_result
        self.on_count = on_count
        self.on_finished = on_finished
        self.error = None
        self.count = 0

        def run() -> None:
            emit = self.on_result or (lambda _message: None)
            try:
                self.count = concat_archives(
                    self.zip_paths,
                    self.output_path,
                    on_progress=emit,
                    on_count=self.on_count,
                )
            except Exception as exc:
                self.error = str(exc)
                emit(f"Error: {exc}")

        super().start(run, on_finished)
