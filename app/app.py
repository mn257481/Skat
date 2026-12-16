from pathlib import Path
import sys

import cv2
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    CaptionLabel,
    CardWidget,
    FluentIcon,
    PlainTextEdit,
    PrimaryToolButton,
    PushButton,
    Slider,
    SubtitleLabel,
    Theme,
    ToolButton,
    setTheme,
    setThemeColor,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_VIDEO = PROJECT_ROOT / "demos" / "1.mp4"


# Convert seconds into a MM:SS formatted string.
def format_time(time_seconds: float) -> str:
    minutes, secs = divmod(int(time_seconds), 60)
    return f"{minutes:02d}:{secs:02d}"


class SkatApp(QWidget):
    # Append a new message line to the report panel.
    def log(self, message: str):
        self.report.appendPlainText(message)

    # Convert an OpenCV BGR frame to QPixmap and scale it to fit the preview label.
    def _render_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        image = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(image).scaled(
            self.video_label.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.video_label.setPixmap(pixmap)

    # Read a frame from OpenCV, render it, and update the slider and time label.
    def _read_and_render_frame(self):
        if self.cap is None:
            return

        ret, frame = self.cap.read()
        if not ret:
            self.paused = True
            self.play_btn.setIcon(FluentIcon.PLAY)
            return

        self.current_frame = frame
        self._render_frame(self.current_frame)

        frame_idx = int(self.cap.get(cv2.CAP_PROP_POS_FRAMES))
        self.timeline.setValue(min(frame_idx, self.total_frames))

        current_sec = frame_idx / self.fps
        total_sec = self.total_frames / self.fps
        self.time_label.setText(f"{format_time(current_sec)} / {format_time(total_sec)}")

    # Called periodically by the timer to advance to the next frame during playback.
    def _next_frame(self):
        if self.cap is None or self.paused or self.is_seeking:
            return
        self._read_and_render_frame()

    # Jump to the specified frame index and render it immediately.
    def _seek_to_frame(self, frame_idx: int):
        if self.cap is None:
            return
        clamped = max(0, min(frame_idx, max(0, self.total_frames - 1)))
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, clamped)
        self._read_and_render_frame()

    # Mark the start of manual handle dragging on the timeline slider.
    def _on_seek_start(self):
        self.is_seeking = True

    # Update time preview while dragging the handle or seek immediately on groove drag.
    def _on_slider_moved(self, frame_idx: int):
        if self.cap is None:
            return
        if self.is_seeking:
            current_sec = frame_idx / self.fps
            total_sec = self.total_frames / self.fps
            self.time_label.setText(f"{format_time(current_sec)} / {format_time(total_sec)}")
        else:
            self._seek_to_frame(frame_idx)

    # Finish handle dragging and seek to the selected frame.
    def _on_seek_end(self):
        self.is_seeking = False
        self._seek_to_frame(self.timeline.value())

    # Toggle playback between playing and paused states.
    def toggle_play(self):
        if self.cap is None:
            return
        self.paused = not self.paused
        self.play_btn.setIcon(FluentIcon.PLAY if self.paused else FluentIcon.PAUSE)

    # Rewind video to the first frame, reset the slider, and resume playback.
    def restart_video(self):
        if self.cap is None:
            return
        self.is_seeking = False
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        self.timeline.setValue(0)
        self.paused = False
        self.play_btn.setIcon(FluentIcon.PAUSE)
        self._read_and_render_frame()

    # Open a video file with OpenCV, configure timeline bounds, and start playback.
    def load_video(self, path: Path):
        if self.cap is not None:
            self.cap.release()

        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            self.log(f"[Błąd] Nie udało się otworzyć: {path.name}")
            return

        self.cap = cap
        self.fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.paused = False

        self.video_title.setText(path.name)
        self.timeline.setRange(0, max(0, self.total_frames - 1))
        self.timeline.setValue(0)
        self.play_btn.setIcon(FluentIcon.PAUSE)

        interval_ms = max(1, int(1000 / self.fps))
        self.timer.start(interval_ms)
        self.log(f"Załadowano: {path.name} ({self.fps:.1f} FPS, {self.total_frames} klatek)")
        self._next_frame()

    # Open a file dialog and load the selected video file.
    def _open_video_dialog(self):
        start_dir = str(DEFAULT_VIDEO.parent if DEFAULT_VIDEO.parent.exists() else PROJECT_ROOT)
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Wybierz plik wideo",
            start_dir,
            "Pliki wideo (*.mp4 *.avi *.mov *.mkv);;Wszystkie pliki (*.*)",
        )
        if file_path:
            self.load_video(Path(file_path))

    # Build the UI layout: left video preview panel and right report panel.
    def _build_ui(self):
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(16)

        # --- Left panel: video preview + controls ---
        video_card = CardWidget(self)
        video_layout = QVBoxLayout(video_card)
        video_layout.setContentsMargins(16, 16, 16, 16)
        video_layout.setSpacing(12)

        video_header = QHBoxLayout()
        self.video_title = SubtitleLabel("Podgląd wideo", video_card)
        self.open_btn = PushButton(FluentIcon.FOLDER, "Otwórz wideo", video_card)
        self.open_btn.clicked.connect(self._open_video_dialog)
        video_header.addWidget(self.video_title)
        video_header.addStretch()
        video_header.addWidget(self.open_btn)
        video_layout.addLayout(video_header)

        self.video_label = QLabel("Brak załadowanego wideo", video_card)
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored
        )
        self.video_label.setMinimumSize(640, 360)
        self.video_label.setStyleSheet(
            "background-color: #09090b; color: #71717a; border-radius: 10px;"
        )
        self.video_label.mousePressEvent = lambda _: self.toggle_play()
        video_layout.addWidget(self.video_label, stretch=1)

        # Playback controls bar
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(10)

        self.play_btn = PrimaryToolButton(FluentIcon.PAUSE, video_card)
        self.play_btn.setToolTip("Odtwarzaj / Pauza")
        self.play_btn.clicked.connect(self.toggle_play)

        self.restart_btn = ToolButton(FluentIcon.SYNC, video_card)
        self.restart_btn.setToolTip("Od początku")
        self.restart_btn.clicked.connect(self.restart_video)

        self.timeline = Slider(Qt.Orientation.Horizontal, video_card)
        self.timeline.setRange(0, 0)
        self.timeline.clicked.connect(self._seek_to_frame)
        self.timeline.sliderPressed.connect(self._on_seek_start)
        self.timeline.sliderMoved.connect(self._on_slider_moved)
        self.timeline.sliderReleased.connect(self._on_seek_end)

        self.time_label = CaptionLabel("00:00 / 00:00", video_card)
        self.time_label.setMinimumWidth(90)
        self.time_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        controls_layout.addWidget(self.play_btn)
        controls_layout.addWidget(self.restart_btn)
        controls_layout.addWidget(self.timeline, stretch=1)
        controls_layout.addWidget(self.time_label)
        video_layout.addLayout(controls_layout)

        # --- Right panel: report ---
        report_card = CardWidget(self)
        report_card.setFixedWidth(340)
        report_layout = QVBoxLayout(report_card)
        report_layout.setContentsMargins(16, 16, 16, 16)
        report_layout.setSpacing(12)

        report_header = QHBoxLayout()
        report_title = SubtitleLabel("Raport", report_card)
        clear_btn = ToolButton(FluentIcon.DELETE, report_card)
        clear_btn.setToolTip("Wyczyść raport")
        clear_btn.clicked.connect(lambda: self.report.clear())
        report_header.addWidget(report_title)
        report_header.addStretch()
        report_header.addWidget(clear_btn)
        report_layout.addLayout(report_header)

        self.report = PlainTextEdit(report_card)
        self.report.setReadOnly(True)
        self.report.setFont(QFont("Consolas", 10))
        self.report.setPlaceholderText("Tutaj pojawią się wyniki analizy gry...")
        report_layout.addWidget(self.report, stretch=1)

        root_layout.addWidget(video_card, stretch=1)
        root_layout.addWidget(report_card)

    # Rescale the current video frame when the window is resized.
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.current_frame is not None:
            self._render_frame(self.current_frame)

    # Stop the timer and release video resources when closing the window.
    def closeEvent(self, event):
        self.timer.stop()
        if self.cap is not None:
            self.cap.release()
        super().closeEvent(event)

    # Initialize the application window, player state, UI, and default video.
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Skat — Analiza gry")
        self.resize(1280, 740)
        self.setMinimumSize(960, 560)
        self.setStyleSheet("SkatApp { background-color: #18181b; }")

        self.cap: cv2.VideoCapture | None = None
        self.paused = False
        self.fps = 30.0
        self.total_frames = 0
        self.current_frame = None
        self.is_seeking = False

        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._next_frame)

        if DEFAULT_VIDEO.exists():
            self.load_video(DEFAULT_VIDEO)
        else:
            self.log("Wybierz plik wideo, aby rozpocząć analizę.")


# Launch the Qt application with the dark Fluent theme and show the main window.
def main():
    app = QApplication(sys.argv)
    setTheme(Theme.DARK)
    setThemeColor("#10b981")

    window = SkatApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
