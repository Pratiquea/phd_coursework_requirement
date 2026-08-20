"""PyQt6 front end: the requirement board.

Each half of the handbook's Ph.D. hierarchy is one rounded panel, and every
sub-requirement inside it is its own rounded block coloured by how far along it
is. Selecting a block fills the detail panel underneath with the courses behind
that verdict. The old tree view lives on in gui_legacy.py.
"""

import os
import sys

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QKeySequence
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QSpinBox, QSplitter, QTabWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from . import catalog, model, report
from .rules import FAIL, PASS, WARN, CheckConfig, evaluate

# Block states. `partial` is the state the old check/cross view could not show:
# the requirement is unmet but some of the work is already done.
DONE, PARTIAL, TODO, WARNING = "done", "partial", "todo", "warn"

STATE_WORD = {
    DONE: "met",
    PARTIAL: "in progress",
    TODO: "not started",
    WARNING: "needs input",
}

# Short block captions. Result.title is a full sentence, too long for a tile.
SHORT_TITLES = {
    "total_credits": ("Total credits", "coursework + dissertation"),
    "dissertation": ("Dissertation", "CPE 799, 24 cr"),
    "credits_700": ("700-level courses", "24 cr, CS 792 and CPE 795 count"),
    "cse_700": ("CSE at 700 level", "9 cr, no 792 / 795 / 793"),
    "credits_600_700": ("600/700-level, further", "18 cr beyond the 24"),
    "seminar": ("Graduate seminar", "CS 792, 3 cr"),
    "comp_exam": ("Comprehensive exam", "CPE 795, 3 cr"),
    "cse_coded": ("CS/CPE-coded credits", "30 of the 42 non-dissertation cr"),
    "core": ("Core courses", "CS 677 and CS 646, B or better"),
    "breadth": ("Breadth areas", "one course from each of three areas"),
    "gpa": ("Graduate GPA", "3.0 for candidacy"),
    "transfer": ("Transfer credits", "24 cr cap, 18 at 700 level"),
    "time_limit": ("8-year limit", "coursework age at graduation"),
    "internship_cap": ("Internship cap", "CS/CPE 694, 3 cr"),
    "independent_cap": ("Independent study cap", "CS/CPE 793, 6 cr"),
}

COLORS = {PASS: QColor("#1a7f37"), FAIL: QColor("#c0362c"), WARN: QColor("#b26a00")}

STYLE = """
QWidget { background: #fbfbfa; color: #23241f; font-size: 13px; }
QLabel#title { font-size: 20px; font-weight: 600; }
QLabel#subtitle { color: #6b6b66; }
QLabel#score { font-size: 17px; font-weight: 600; }
QFrame#card { background: #ffffff; border: 1px solid #e3e3df; border-radius: 8px; }

QFrame#group {
    background: #ffffff; border: 1px solid #dedeD9; border-radius: 18px;
}
QLabel#groupTitle { font-size: 15px; font-weight: 600; }
QLabel#groupCount { color: #6b6b66; font-weight: 600; }

QFrame#tile { border-radius: 12px; border: 1px solid #e3e3df; background: #f7f7f5; }
QFrame#tile:focus { border-width: 2px; }
QLabel#tileName { font-weight: 600; }
QLabel#tileHint { color: #7c7c76; font-size: 11px; }
QLabel#tileValue { font-size: 14px; font-weight: 600; }
QLabel#tileState { font-size: 11px; font-weight: 600; letter-spacing: 0.4px; }

QFrame#tile[state="done"] { background: #ecf6ef; border-color: #b7dcc4; }
QFrame#tile[state="done"] QLabel#tileValue,
QFrame#tile[state="done"] QLabel#tileState { color: #1a7f37; }
QFrame#tile[state="partial"] { background: #fdf5e8; border-color: #e8cfa0; }
QFrame#tile[state="partial"] QLabel#tileValue,
QFrame#tile[state="partial"] QLabel#tileState { color: #b26a00; }
QFrame#tile[state="todo"] { background: #fceeed; border-color: #eec7c3; }
QFrame#tile[state="todo"] QLabel#tileValue,
QFrame#tile[state="todo"] QLabel#tileState { color: #c0362c; }
QFrame#tile[state="warn"] { background: #f3f3f0; border-color: #dcdcd7; }
QFrame#tile[state="warn"] QLabel#tileValue,
QFrame#tile[state="warn"] QLabel#tileState { color: #6b6b66; }
QFrame#tile[selected="yes"] { border-width: 2px; border-color: #23241f; }

QProgressBar {
    border: none; background: #e4e4df; border-radius: 3px; height: 5px;
    text-align: center; color: transparent;
}
QProgressBar::chunk { background: #9a9a95; border-radius: 3px; }
QProgressBar[state="done"]::chunk { background: #1a7f37; }
QProgressBar[state="partial"]::chunk { background: #d18f18; }
QProgressBar[state="todo"]::chunk { background: #c0362c; }
QProgressBar[state="warn"]::chunk { background: #b0b0aa; }
QProgressBar#groupBar { height: 8px; border-radius: 4px; }
QProgressBar#groupBar::chunk { border-radius: 4px; }

QPushButton {
    background: #ffffff; border: 1px solid #d6d6d1; border-radius: 6px;
    padding: 6px 14px;
}
QPushButton:hover { background: #f2f2ef; }
QPushButton:pressed { background: #e8e8e4; }
QTableWidget, QPlainTextEdit {
    background: #ffffff; border: 1px solid #e3e3df; border-radius: 8px;
}
QHeaderView::section {
    background: #f4f4f1; border: none; border-bottom: 1px solid #e3e3df;
    padding: 6px; font-weight: 600;
}
QTabBar::tab {
    background: transparent; padding: 7px 16px; border-bottom: 2px solid transparent;
}
QTabBar::tab:selected { border-bottom: 2px solid #23241f; font-weight: 600; }
QTabWidget::pane { border: none; }
QScrollArea { border: none; }
"""

SEASONS = ["Spring", "Summer", "Fall", "Winter"]
SEASON_MONTH = {"Spring": 1, "Summer": 6, "Fall": 8, "Winter": 12}


def tile_state(result) -> str:
    """Map a rule verdict onto one of the four block colours."""
    if result.status == PASS:
        return DONE
    if result.status == WARN:
        return WARNING
    # A blown cap is a hard failure: being 90% of the way to the ceiling is not
    # progress, so caps never take the amber state.
    if result.cap:
        return TODO
    fraction = result.fraction
    if fraction:
        return PARTIAL
    return TODO


def repolish(widget, **properties):
    """Set Qt style properties and force the stylesheet to be re-evaluated."""
    for name, value in properties.items():
        widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class PasteDialog(QDialog):
    def __init__(self, parent=None, text=""):
        super().__init__(parent)
        self.setWindowTitle("Paste course list")
        self.resize(640, 460)
        layout = QVBoxLayout(self)
        hint = QLabel("One course per line: code, title, credits, grade, term, "
                      "transfer\nExample:  CS 677, Analysis of Algorithms, 3, A, "
                      "Fall 2021, no\nA header line is optional.")
        hint.setObjectName("subtitle")
        layout.addWidget(hint)
        self.editor = QPlainTextEdit(text)
        self.editor.setFont(QFont("monospace", 11))
        layout.addWidget(self.editor)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def text(self) -> str:
        return self.editor.toPlainText()


class RequirementTile(QFrame):
    """One sub-requirement: name, count, state word, and a progress bar."""

    clicked = pyqtSignal(str)

    def __init__(self, key, parent=None):
        super().__init__(parent)
        self.key = key
        self.setObjectName("tile")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        name, hint = SHORT_TITLES.get(key, (key, ""))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 8, 13, 8)
        layout.setSpacing(2)
        self.name = QLabel(name)
        self.name.setObjectName("tileName")
        self.hint = QLabel(hint)
        self.hint.setObjectName("tileHint")
        self.value = QLabel("-")
        self.value.setObjectName("tileValue")
        self.state_label = QLabel("")
        self.state_label.setObjectName("tileState")
        self.bar = QProgressBar()
        self.bar.setObjectName("tileBar")
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)

        bottom = QHBoxLayout()
        bottom.addWidget(self.value)
        bottom.addStretch(1)
        bottom.addWidget(self.state_label)
        layout.addWidget(self.name)
        layout.addWidget(self.hint)
        layout.addLayout(bottom)
        layout.addWidget(self.bar)

    def set_result(self, result):
        state = tile_state(result)
        self.value.setText(result.summary)
        # The state word carries the verdict for anyone who cannot rely on the
        # colour, and the tooltip carries the handbook reference.
        self.state_label.setText(STATE_WORD[state].upper())
        self.setToolTip("%s\nHandbook section %s" % (result.title, result.reference))
        fraction = result.fraction
        self.bar.setVisible(fraction is not None)
        if fraction is not None:
            self.bar.setValue(int(round(fraction * 1000)))
        for widget in (self, self.value, self.state_label, self.bar):
            repolish(widget, state=state)

    def set_selected(self, selected):
        repolish(self, selected="yes" if selected else "no")

    def mousePressEvent(self, event):
        self.setFocus()
        self.clicked.emit(self.key)
        super().mousePressEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.key)
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        # Arrow-key tabbing through the board should move the detail panel too.
        self.clicked.emit(self.key)
        super().focusInEvent(event)


class GroupPanel(QFrame):
    """One half of the hierarchy: a heading, an optional headline bar, tiles."""

    tile_clicked = pyqtSignal(str)

    def __init__(self, group, parent=None):
        super().__init__(parent)
        self.setObjectName("group")
        self.group = group
        self.tiles = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 14)
        layout.setSpacing(7)

        head = QHBoxLayout()
        title = QLabel(group["title"])
        title.setObjectName("groupTitle")
        self.count = QLabel("")
        self.count.setObjectName("groupCount")
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.count)
        layout.addLayout(head)

        subtitle = QLabel(group["subtitle"])
        subtitle.setObjectName("subtitle")
        layout.addWidget(subtitle)

        self.headline_value = QLabel("")
        self.headline_bar = QProgressBar()
        self.headline_bar.setObjectName("groupBar")
        self.headline_bar.setTextVisible(False)
        self.headline_bar.setRange(0, 1000)
        layout.addWidget(self.headline_value)
        layout.addWidget(self.headline_bar)

        grid = QGridLayout()
        grid.setHorizontalSpacing(9)
        grid.setVerticalSpacing(8)
        for index, key in enumerate(group["keys"]):
            tile = RequirementTile(key)
            tile.clicked.connect(self.tile_clicked)
            self.tiles[key] = tile
            grid.addWidget(tile, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch(1)

    def update_results(self, by_key):
        keys = [k for k in self.group["keys"] if k in by_key]
        met = sum(1 for k in keys if by_key[k].status == PASS)
        self.count.setText("%d of %d met" % (met, len(keys)))
        for key in keys:
            self.tiles[key].set_result(by_key[key])

        headline = by_key.get(self.group["headline"] or "")
        if headline is None:
            # No single rule sums this panel up, so the bar tracks tiles met.
            fraction = float(met) / len(keys) if keys else 0.0
            state = DONE if met == len(keys) else (PARTIAL if met else TODO)
            self.headline_value.setText("%d of %d sub-requirements met" % (met, len(keys)))
        else:
            fraction = headline.fraction or 0.0
            state = tile_state(headline)
            self.headline_value.setText("%s - %s" % (headline.summary,
                                                     STATE_WORD[state]))
        self.headline_bar.setValue(int(round(fraction * 1000)))
        repolish(self.headline_bar, state=state)


class DetailPanel(QWidget):
    """Evidence for the selected block: summary, courses, notes, reference."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        head = QHBoxLayout()
        self.title = QLabel("Select a requirement block to see the courses behind it.")
        self.title.setObjectName("score")
        self.reference = QLabel("")
        self.reference.setObjectName("subtitle")
        head.addWidget(self.title)
        head.addStretch(1)
        head.addWidget(self.reference)
        layout.addLayout(head)
        self.body = QPlainTextEdit()
        self.body.setReadOnly(True)
        layout.addWidget(self.body, 1)

    def show_result(self, result):
        self.title.setText("%s - %s" % (result.title, result.summary))
        self.reference.setText("Handbook section %s" % result.reference)
        lines = list(result.details)
        if result.note:
            lines.append("")
            lines.append("Note: " + result.note)
        self.body.setPlainText("\n".join(lines) or "Nothing to show for this rule.")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ph.D. Course Requirement Checker - CSE, UNR")
        self.resize(1200, 900)
        self.courses = []
        self.problems = []
        self.results = []
        self.by_key = {}
        self.selected = None
        self.source = "no transcript loaded"
        self._build()
        self._build_menu()
        self.refresh()

    # construction
    def _build(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 16, 20, 16)
        outer.setSpacing(12)

        title = QLabel("Ph.D. in Computer Science and Engineering")
        title.setObjectName("title")
        subtitle = QLabel("Course requirement check against the CSE Graduate "
                          "Program Handbook, University of Nevada, Reno")
        subtitle.setObjectName("subtitle")
        outer.addWidget(title)
        outer.addWidget(subtitle)
        outer.addLayout(self._build_controls())
        outer.addWidget(self._build_summary())
        split = QSplitter(Qt.Orientation.Vertical)
        split.setChildrenCollapsible(False)
        split.addWidget(self._build_board())
        split.addWidget(self._build_bottom())
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 2)
        split.setSizes([600, 230])
        outer.addWidget(split, 1)

        self.statusBar().showMessage("Load a CSV or paste a course list to begin.")

    def _build_board(self) -> QWidget:
        board = QWidget()
        row = QHBoxLayout(board)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)
        self.panels = []
        for group in catalog.REQUIREMENT_GROUPS:
            panel = GroupPanel(group)
            panel.tile_clicked.connect(self.on_tile)
            self.panels.append(panel)
            row.addWidget(panel, 1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(board)
        return scroll

    def _build_bottom(self) -> QWidget:
        self.tabs = QTabWidget()
        self.detail = DetailPanel()
        self.tabs.addTab(self.detail, "Requirement detail")

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["Code", "Title", "Credits", "Grade", "Term", "Transfer", "Level"])
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.tabs.addTab(self.table, "Courses")

        self.issues = QPlainTextEdit()
        self.issues.setReadOnly(True)
        self.tabs.addTab(self.issues, "Input notes")
        # The board is the point of the window; the detail area stays a strip.
        self.tabs.setMinimumHeight(130)
        return self.tabs

    def _build_controls(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        load = QPushButton("Load CSV…")
        load.clicked.connect(self.on_load_csv)
        paste = QPushButton("Paste courses…")
        paste.clicked.connect(self.on_paste)
        sample = QPushButton("Load sample")
        sample.clicked.connect(self.on_sample)
        export = QPushButton("Export report…")
        export.clicked.connect(self.on_export)
        for widget in (load, paste, sample, export):
            row.addWidget(widget)

        row.addSpacing(16)
        row.addWidget(QLabel("Graduation term:"))
        self.season = QComboBox()
        self.season.addItems(SEASONS)
        self.season.setCurrentText("Spring")
        self.season.currentIndexChanged.connect(self.refresh)
        self.year = QSpinBox()
        self.year.setRange(1990, 2100)
        self.year.setValue(2027)
        self.year.valueChanged.connect(self.refresh)
        row.addWidget(self.season)
        row.addWidget(self.year)

        row.addStretch(1)
        self.waive_677 = QCheckBox("CS 677 done as undergrad")
        self.waive_646 = QCheckBox("CS 646 done as undergrad")
        self.transfer_ms = QCheckBox("Transfers from a completed M.S.")
        self.transfer_ms.setChecked(True)
        self.transfer_ms.setToolTip(
            "Credits from a completed master's are exempt from the 8-year limit "
            "(handbook 3.2).")
        for box in (self.waive_677, self.waive_646, self.transfer_ms):
            box.stateChanged.connect(self.refresh)
            row.addWidget(box)
        return row

    def _build_summary(self) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(6)
        top = QHBoxLayout()
        self.score = QLabel("0 of 0 requirements met")
        self.score.setObjectName("score")
        self.source_label = QLabel(self.source)
        self.source_label.setObjectName("subtitle")
        top.addWidget(self.score)
        top.addStretch(1)
        top.addWidget(self.source_label)
        layout.addLayout(top)
        self.progress = QProgressBar()
        self.progress.setObjectName("groupBar")
        self.progress.setTextVisible(False)
        layout.addWidget(self.progress)
        return card

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("&File")
        for text, slot, shortcut in (
                ("Load CSV…", self.on_load_csv, QKeySequence.StandardKey.Open),
                ("Paste courses…", self.on_paste, "Ctrl+V"),
                ("Export report…", self.on_export, QKeySequence.StandardKey.Save)):
            action = QAction(text, self)
            action.triggered.connect(slot)
            action.setShortcut(shortcut)
            file_menu.addAction(action)
        file_menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.close)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        file_menu.addAction(quit_action)

    # actions
    def on_load_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open course CSV", os.path.expanduser("~"),
            "CSV files (*.csv);;All files (*)")
        if not path:
            return
        try:
            courses, problems = model.load_csv(path)
        except (IOError, OSError) as exc:
            QMessageBox.critical(self, "Could not read file", str(exc))
            return
        self.set_courses(courses, problems, os.path.basename(path))

    def on_paste(self):
        dialog = PasteDialog(self, ",".join(model.CSV_FIELDS) + "\n")
        if dialog.exec() == QDialog.DialogCode.Accepted:
            courses, problems = model.load_csv_text(dialog.text())
            self.set_courses(courses, problems, "pasted list")

    def on_sample(self):
        courses, problems = model.load_csv_text(model.SAMPLE_CSV)
        self.set_courses(courses, problems, "sample transcript")

    def on_export(self):
        if not self.results:
            QMessageBox.information(self, "Nothing to export", "Load a transcript first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save report", os.path.expanduser("~/phd_requirement_report.txt"),
            "Text files (*.txt);;All files (*)")
        if not path:
            return
        header = "Transcript: %s\nGraduation term: %s %d" % (
            self.source, self.season.currentText(), self.year.value())
        with open(path, "w") as handle:
            handle.write(report.render(self.results, header))
        self.statusBar().showMessage("Report written to %s" % path, 6000)

    def on_tile(self, key):
        self.selected = key
        for panel in self.panels:
            for tile_key, tile in panel.tiles.items():
                tile.set_selected(tile_key == key)
        result = self.by_key.get(key)
        if result is not None:
            self.detail.show_result(result)
            self.tabs.setCurrentWidget(self.detail)

    def set_courses(self, courses, problems, source):
        self.courses = courses
        self.problems = problems
        self.source = source
        self.refresh()
        met = sum(1 for r in self.results if r.status == PASS)
        self.statusBar().showMessage(
            "Loaded %d course(s) from %s - %d of %d requirements met"
            % (len(courses), source, met, len(self.results)))

    # rendering
    def config(self) -> CheckConfig:
        return CheckConfig(
            grad_year=self.year.value(),
            grad_month=SEASON_MONTH[self.season.currentText()],
            core_waived={"CS 677": self.waive_677.isChecked(),
                         "CS 646": self.waive_646.isChecked()},
            transfer_from_completed_ms=self.transfer_ms.isChecked())

    def refresh(self):
        self.results = evaluate(self.courses, self.config())
        self.by_key = dict((r.key, r) for r in self.results)
        for panel in self.panels:
            panel.update_results(self.by_key)
        self._fill_table()
        self._fill_issues()
        met = sum(1 for r in self.results if r.status == PASS)
        self.score.setText("%d of %d requirements met" % (met, len(self.results)))
        self.progress.setMaximum(len(self.results) or 1)
        self.progress.setValue(met)
        repolish(self.progress,
                 state=DONE if met == len(self.results) else PARTIAL)
        self.source_label.setText("%s - %d course(s)" % (self.source, len(self.courses)))
        if self.selected in self.by_key:
            self.detail.show_result(self.by_key[self.selected])

    def _fill_table(self):
        self.table.setRowCount(len(self.courses))
        for row, c in enumerate(self.courses):
            values = [c.code, c.title, ("%g" % c.credits), c.grade,
                      c.raw_term, "yes" if c.transfer else "no",
                      str(c.level) if c.level else "below 600"]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if c.level == 0:
                    cell.setForeground(COLORS[WARN])
                self.table.setItem(row, col, cell)

    def _fill_issues(self):
        lines = list(self.problems)
        undated = [c.code for c in self.courses if c.term is None and c.raw_term]
        if undated:
            lines.append("Term not understood for: " + ", ".join(undated))
        missing_title = [c.code for c in self.courses if not c.title]
        if missing_title:
            lines.append("No title given, so these cannot match a breadth area: " +
                         ", ".join(missing_title))
        if not lines:
            lines = ["Every input row was read cleanly."]
        self.issues.setPlainText("\n".join(lines))


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    app = QApplication(argv)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    csv_args = [a for a in argv[1:] if a.lower().endswith(".csv")]
    if csv_args and os.path.exists(csv_args[0]):
        courses, problems = model.load_csv(csv_args[0])
        window.set_courses(courses, problems, os.path.basename(csv_args[0]))
    window.show()
    return app.exec()
