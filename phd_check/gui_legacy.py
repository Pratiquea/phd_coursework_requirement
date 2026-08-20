"""Legacy PyQt6 front end: a tree of requirements, one check or cross per row.

Superseded by the requirement board in gui.py. Kept working and unchanged so
`check_requirements.py --legacy` can still open it; do not extend it.
"""

import os
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QColor, QFont, QKeySequence
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFrame, QHBoxLayout, QHeaderView, QLabel, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QTabWidget,
    QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from . import model, report
from .rules import FAIL, PASS, WARN, CheckConfig, evaluate

CHECK, CROSS, QUERY = "✓", "✗", "!"
COLORS = {
    PASS: QColor("#1a7f37"),
    FAIL: QColor("#c0362c"),
    WARN: QColor("#b26a00"),
}
MARKS = {PASS: CHECK, FAIL: CROSS, WARN: QUERY}

STYLE = """
QWidget { background: #fbfbfa; color: #23241f; font-size: 13px; }
QLabel#title { font-size: 20px; font-weight: 600; }
QLabel#subtitle { color: #6b6b66; }
QLabel#score { font-size: 17px; font-weight: 600; }
QFrame#card { background: #ffffff; border: 1px solid #e3e3df; border-radius: 8px; }
QPushButton {
    background: #ffffff; border: 1px solid #d6d6d1; border-radius: 6px;
    padding: 6px 14px;
}
QPushButton:hover { background: #f2f2ef; }
QPushButton:pressed { background: #e8e8e4; }
QTreeWidget, QTableWidget, QPlainTextEdit {
    background: #ffffff; border: 1px solid #e3e3df; border-radius: 8px;
}
QTreeWidget::item { padding: 4px 2px; }
QHeaderView::section {
    background: #f4f4f1; border: none; border-bottom: 1px solid #e3e3df;
    padding: 6px; font-weight: 600;
}
QTabBar::tab {
    background: transparent; padding: 7px 16px; border-bottom: 2px solid transparent;
}
QTabBar::tab:selected { border-bottom: 2px solid #23241f; font-weight: 600; }
QTabWidget::pane { border: none; }
QProgressBar {
    border: none; background: #e8e8e4; border-radius: 4px; height: 8px;
    text-align: center; color: transparent;
}
QProgressBar::chunk { background: #1a7f37; border-radius: 4px; }
"""

SEASONS = ["Spring", "Summer", "Fall", "Winter"]
SEASON_MONTH = {"Spring": 1, "Summer": 6, "Fall": 8, "Winter": 12}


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


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ph.D. Course Requirement Checker - CSE, UNR")
        self.resize(1020, 720)
        self.courses = []
        self.problems = []
        self.results = []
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

        self.tabs = QTabWidget()
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["", "Requirement", "Status"])
        self.tree.setAlternatingRowColors(False)
        self.tree.setRootIsDecorated(True)
        head = self.tree.header()
        head.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tree.setColumnWidth(0, 34)
        head.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        head.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabs.addTab(self.tree, "Requirements")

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
        outer.addWidget(self.tabs, 1)

        self.statusBar().showMessage("Load a CSV or paste a course list to begin.")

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

    def set_courses(self, courses, problems, source):
        self.courses = courses
        self.problems = problems
        self.source = source
        self.refresh()
        met = sum(1 for r in self.results if r.status == PASS)
        self.statusBar().showMessage(
            "Loaded %d course(s) from %s - %d of %d requirements met"
            % (len(courses), source, met, len(self.results)))

    # rendering fxns
    def config(self) -> CheckConfig:
        return CheckConfig(
            grad_year=self.year.value(),
            grad_month=SEASON_MONTH[self.season.currentText()],
            core_waived={"CS 677": self.waive_677.isChecked(),
                         "CS 646": self.waive_646.isChecked()},
            transfer_from_completed_ms=self.transfer_ms.isChecked())

    def refresh(self):
        self.results = evaluate(self.courses, self.config())
        self._fill_tree()
        self._fill_table()
        self._fill_issues()
        met = sum(1 for r in self.results if r.status == PASS)
        self.score.setText("%d of %d requirements met" % (met, len(self.results)))
        self.progress.setMaximum(len(self.results) or 1)
        self.progress.setValue(met)
        self.source_label.setText("%s - %d course(s)" % (self.source, len(self.courses)))

    def _fill_tree(self):
        self.tree.clear()
        bold = QFont()
        bold.setBold(True)
        for result in self.results:
            item = QTreeWidgetItem(["", result.title, result.summary])
            item.setText(0, MARKS.get(result.status, CROSS))
            color = COLORS.get(result.status, COLORS[FAIL])
            item.setForeground(0, color)
            item.setForeground(2, color)
            item.setTextAlignment(0, Qt.AlignmentFlag.AlignCenter)
            item.setFont(0, bold)
            item.setToolTip(1, "Handbook section %s" % result.reference)
            for detail in result.details:
                child = QTreeWidgetItem(["", detail, ""])
                child.setForeground(1, QColor("#4c4c48"))
                item.addChild(child)
            if result.note:
                note = QTreeWidgetItem(["", "Note: " + result.note, ""])
                note.setForeground(1, QColor("#6b6b66"))
                item.addChild(note)
            section = QTreeWidgetItem(["", "Handbook section %s" % result.reference, ""])
            section.setForeground(1, QColor("#9a9a95"))
            item.addChild(section)
            self.tree.addTopLevelItem(item)
            item.setExpanded(result.status != PASS)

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
