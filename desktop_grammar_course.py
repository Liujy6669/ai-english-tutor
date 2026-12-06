# -*- coding: utf-8 -*-
"""系统语法课：分模块、分段讲解、每段一题的互动课程。"""
from __future__ import annotations

import json

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from desktop_app import (
    APP_HOME, BORDER, INK, MUTED, ORANGE, ORANGE_SOFT, SURFACE, TEAL,
    TEAL_DARK, TEAL_SOFT, PageHeading, Store, clear_layout, style_primary,
)

COURSE_FILE = APP_HOME / "kb" / "grammar_course.json"


def _label(text: str, name: str = "bodyText") -> QLabel:
    lab = QLabel(text)
    lab.setObjectName(name)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.PlainText)
    lab.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
    return lab


def _button(text: str, name: str = "outline") -> QPushButton:
    btn = QPushButton(text)
    btn.setObjectName(name)
    btn.setCursor(Qt.PointingHandCursor)
    return btn


class AskCard(QFrame):
    """每段讲解后的理解检查；答完才能继续。"""

    answered = Signal(bool)

    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self.answer = int(data.get("answer", 0))
        self.explain = data.get("explain", "")
        self.done = False
        self.setObjectName("askCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(15, 12, 15, 13)
        lay.setSpacing(7)

        kicker = QLabel("停一下 · 检查理解")
        kicker.setObjectName("askKicker")
        lay.addWidget(kicker)
        lay.addWidget(_label(data.get("question", ""), "askQuestion"))

        self.options = []
        for index, option in enumerate(data.get("options", [])):
            btn = QPushButton(option)
            btn.setObjectName("askOption")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("index", index)
            btn.clicked.connect(lambda checked=False, i=index: self.choose(i))
            lay.addWidget(btn)
            self.options.append(btn)

        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        self.feedback.setVisible(False)
        lay.addWidget(self.feedback)

    def choose(self, index: int):
        if self.done:
            return
        self.done = True
        correct = index == self.answer
        for i, btn in enumerate(self.options):
            btn.setEnabled(False)
            if i == self.answer:
                btn.setStyleSheet(
                    f"QPushButton {{ background: {TEAL_SOFT}; border: 1px solid #73A990; "
                    f"color: {TEAL}; font-weight: 700; text-align: left; padding: 8px 10px; border-radius: 8px; }}"
                )
            elif i == index:
                btn.setStyleSheet(
                    f"QPushButton {{ background: {ORANGE_SOFT}; border: 1px solid #D89A82; "
                    f"color: #A9472B; text-align: left; padding: 8px 10px; border-radius: 8px; }}"
                )
            else:
                btn.setStyleSheet(
                    "QPushButton { background: #F5F1E8; border: 1px solid #E7E1D5; "
                    "color: #8D938B; text-align: left; padding: 8px 10px; border-radius: 8px; }"
                )
        prefix = "✓ 答对了。" if correct else "✗ 这次没选对，先看解析。"
        self.feedback.setText(prefix + " " + self.explain)
        self.feedback.setStyleSheet(f"color: {TEAL if correct else ORANGE}; font-size: 11px;")
        self.feedback.setVisible(True)
        self.answered.emit(correct)


class GrammarCoursePage(QWidget):
    ask_teacher = Signal(str)

    def __init__(self, store: Store, parent=None):
        super().__init__(parent)
        self.store = store
        self.data = self._load()
        self.lessons = self.data.get("lessons", []) if self.data else []
        self.by_id = {lesson["id"]: lesson for lesson in self.lessons}
        saved = store.get("grammar_course", {})
        if not isinstance(saved, dict):
            saved = {}
        self.completed = set(saved.get("completed", []))
        self.current_id = saved.get("current") if saved.get("current") in self.by_id else None
        if not self.current_id and self.lessons:
            self.current_id = self.lessons[0]["id"]
        self.segment_index = 0
        self.ask_done = False
        self.nav_buttons: dict[str, QPushButton] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 25, 36, 22)
        outer.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(14)
        total = len(self.lessons)
        head.addWidget(PageHeading(
            "SYSTEM · 系统语法",
            "边讲边问，从 0 搭一套完整语法",
            self.data.get("subtitle", f"{total} 节微课：每段讲一个细点，马上检查，答完继续。"),
        ), 1)

        progress_card = QFrame()
        progress_card.setObjectName("progressCard")
        progress_card.setFixedWidth(210)
        pl = QVBoxLayout(progress_card)
        pl.setContentsMargins(14, 10, 14, 11)
        pl.setSpacing(5)
        phead = QHBoxLayout()
        ptitle = QLabel("学习进度")
        ptitle.setObjectName("tiny")
        self.progress_text = QLabel(f"0 / {total}")
        self.progress_text.setStyleSheet(f"color: {TEAL}; font-size: 13px; font-weight: 700;")
        phead.addWidget(ptitle)
        phead.addStretch(1)
        phead.addWidget(self.progress_text)
        pl.addLayout(phead)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(7)
        self.progress_bar.setMaximum(max(total, 1))
        pl.addWidget(self.progress_bar)
        self.progress_hint = QLabel("完成一节，点“完成本节”")
        self.progress_hint.setObjectName("tiny")
        pl.addWidget(self.progress_hint)
        head.addWidget(progress_card)
        outer.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(17)
        body.addWidget(self._build_catalog())

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setObjectName("courseScroll")
        self.content = QWidget()
        self.content_lay = QVBoxLayout(self.content)
        self.content_lay.setContentsMargins(2, 0, 10, 16)
        self.content_lay.setSpacing(9)
        self.scroll.setWidget(self.content)
        body.addWidget(self.scroll, 1)
        outer.addLayout(body, 1)

        self.update_progress()
        if self.lessons:
            self.open_lesson(self.current_id)

    def _load(self) -> dict:
        try:
            return json.loads(COURSE_FILE.read_text("utf-8"))
        except Exception:
            return {}

    def _build_catalog(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("coursePanel")
        panel.setFixedWidth(254)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(11, 12, 11, 12)
        lay.setSpacing(5)
        title = QLabel("课程目录")
        title.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {INK};")
        lay.addWidget(title)
        hint = QLabel("按模块顺序学；点任意一节可跳转")
        hint.setObjectName("tiny")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        self.catalog_lay = QVBoxLayout(inner)
        self.catalog_lay.setContentsMargins(0, 4, 0, 0)
        self.catalog_lay.setSpacing(1)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for stage in self.data.get("stages", []):
            stage_label = QLabel(stage.get("name", ""))
            stage_label.setObjectName("courseStage")
            stage_label.setWordWrap(True)
            self.catalog_lay.addWidget(stage_label)
            for lesson in self.lessons:
                if lesson.get("stage") != stage.get("id"):
                    continue
                btn = QPushButton("")
                btn.setObjectName("courseItem")
                btn.setCheckable(True)
                btn.setCursor(Qt.PointingHandCursor)
                btn.setToolTip(lesson.get("title", ""))
                btn.setFixedHeight(29)
                btn.clicked.connect(lambda checked=False, lid=lesson["id"]: self.open_lesson(lid))
                self.nav_group.addButton(btn)
                self.nav_buttons[lesson["id"]] = btn
                self.catalog_lay.addWidget(btn)
        self.catalog_lay.addStretch(1)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        return panel

    def update_progress(self):
        total = len(self.lessons)
        done = len([lid for lid in self.completed if lid in self.by_id])
        self.progress_text.setText(f"{done} / {total}")
        self.progress_bar.setMaximum(max(total, 1))
        self.progress_bar.setValue(done)
        self.progress_hint.setText("已完成全部课程" if total and done >= total else "完成一节，点“完成本节”")

    def _refresh_nav(self):
        for lesson in self.lessons:
            btn = self.nav_buttons.get(lesson["id"])
            if btn is None:
                continue
            mark = "✓ " if lesson["id"] in self.completed else f"{lesson['index']:02d} "
            btn.setText(mark + lesson.get("short", lesson["title"]))
            btn.setChecked(lesson["id"] == self.current_id)

    def _save(self):
        self.store.set("grammar_course", {
            "completed": sorted(self.completed),
            "current": self.current_id,
        })
        self.store.save()

    def open_lesson(self, lesson_id: str, segment: int = 0):
        lesson = self.by_id.get(lesson_id)
        if lesson is None:
            return
        self.current_id = lesson_id
        self.segment_index = max(0, min(int(segment), len(lesson.get("segments", [])) - 1))
        self.ask_done = False
        self._save()
        self._refresh_nav()
        self._render_lesson(lesson)
        self.scroll.verticalScrollBar().setValue(0)
        QTimer.singleShot(0, self._settle)

    def _settle(self):
        try:
            self.content_lay.activate()
            self.content.adjustSize()
            self.scroll.widget().updateGeometry()
        except Exception:
            pass

    def _render_lesson(self, lesson: dict):
        clear_layout(self.content_lay)
        segments = lesson.get("segments", [])
        if not segments:
            self.content_lay.addWidget(_label("这一节还没有内容。"))
            return
        seg = segments[self.segment_index]

        header = QFrame()
        header.setObjectName("lessonHeader")
        header.setAttribute(Qt.WA_StyledBackground, True)
        hl = QVBoxLayout(header)
        hl.setContentsMargins(20, 14, 20, 15)
        hl.setSpacing(6)

        meta = QHBoxLayout()
        meta.setSpacing(6)
        num = QLabel(f"LESSON {lesson['index']:02d}")
        num.setObjectName("lessonKicker")
        meta.addWidget(num)
        level = QLabel(lesson.get("level", "基础"))
        level.setObjectName("lessonChip")
        meta.addWidget(level)
        minutes = QLabel(f"约 {lesson.get('minutes', 12)} 分钟 · {len(segments)} 段")
        minutes.setObjectName("tiny")
        meta.addWidget(minutes)
        meta.addStretch(1)
        if lesson["id"] in self.completed:
            done = QLabel("已完成 ✓")
            done.setStyleSheet(f"color: {TEAL}; font-size: 11px; font-weight: 700;")
            meta.addWidget(done)
        hl.addLayout(meta)

        title = _label(lesson.get("title", ""), "lessonTitle")
        hl.addWidget(title)
        goal = _label("本节目标：" + lesson.get("goal", ""), "lessonGoal")
        hl.addWidget(goal)
        self.content_lay.addWidget(header)

        # 分段进度
        line = QHBoxLayout()
        line.setSpacing(5)
        seg_label = QLabel(f"第 {self.segment_index + 1} / {len(segments)} 段")
        seg_label.setStyleSheet(f"color: {TEAL}; font-size: 11px; font-weight: 700;")
        line.addWidget(seg_label)
        for i in range(len(segments)):
            dot = QLabel("●" if i == self.segment_index else "○")
            dot.setStyleSheet(
                f"color: {TEAL if i <= self.segment_index else '#C9C2B4'}; font-size: 9px;"
            )
            line.addWidget(dot)
        line.addStretch(1)
        seg_title = QLabel(seg.get("title", ""))
        seg_title.setStyleSheet(f"color: {INK}; font-size: 12px; font-weight: 700;")
        line.addWidget(seg_title)
        self.content_lay.addLayout(line)

        for block in seg.get("blocks", []):
            widget = self._render_block(block)
            if widget is not None:
                self.content_lay.addWidget(widget)

        ask = seg.get("ask")
        if ask:
            self.ask_card = AskCard(ask)
            self.ask_card.answered.connect(self._on_ask_answered)
            self.content_lay.addWidget(self.ask_card)
        else:
            self.ask_card = None
            self.ask_done = True

        self.content_lay.addWidget(self._build_nav(lesson, seg))
        self.content_lay.addStretch(1)
        QTimer.singleShot(0, self._settle)

    def _render_block(self, block: dict) -> QWidget | None:
        kind = block.get("type")
        if kind == "p":
            lab = _label(block.get("text", ""))
            lab.setContentsMargins(3, 2, 3, 2)
            return lab
        if kind == "h":
            lab = _label(block.get("text", ""), "lessonH")
            lab.setContentsMargins(3, 12, 3, 1)
            return lab
        if kind == "rule":
            card = QFrame()
            card.setObjectName("ruleCard")
            card.setAttribute(Qt.WA_StyledBackground, True)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(15, 11, 15, 12)
            lay.setSpacing(3)
            t = QLabel(block.get("title", "一句话规则"))
            t.setStyleSheet(f"color: {TEAL}; font-size: 10px; font-weight: 700; letter-spacing: 1px;")
            lay.addWidget(t)
            lay.addWidget(_label(block.get("text", ""), "ruleText"))
            return card
        if kind == "special":
            card = QFrame()
            card.setObjectName("specialCard")
            card.setAttribute(Qt.WA_StyledBackground, True)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(15, 11, 15, 12)
            lay.setSpacing(4)
            t = QLabel(block.get("title", "特殊用法 / 易错点"))
            t.setObjectName("specialTitle")
            lay.addWidget(t)
            for item in block.get("items", []):
                lab = _label("•  " + item, "specialItem")
                lay.addWidget(lab)
            return card
        if kind == "example":
            card = QFrame()
            card.setObjectName("exampleCard")
            card.setAttribute(Qt.WA_StyledBackground, True)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(15, 10, 15, 11)
            lay.setSpacing(2)
            en = _label(block.get("en", ""), "exampleEn")
            en.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lay.addWidget(en)
            lay.addWidget(_label(block.get("zh", ""), "exampleZh"))
            note = block.get("note")
            if note:
                lay.addWidget(_label(note, "exampleNote"))
            return card
        if kind == "tip":
            card = QFrame()
            card.setObjectName("tipCard")
            card.setAttribute(Qt.WA_StyledBackground, True)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(15, 10, 15, 11)
            lay.setSpacing(3)
            t = QLabel("考场提醒")
            t.setStyleSheet(f"color: {ORANGE}; font-size: 10px; font-weight: 700;")
            lay.addWidget(t)
            lay.addWidget(_label(block.get("text", ""), "tipText"))
            return card
        if kind == "table":
            return self._render_table(block)
        return None

    def _render_table(self, block: dict) -> QWidget:
        card = QFrame()
        card.setObjectName("tableCard")
        card.setAttribute(Qt.WA_StyledBackground, True)
        grid = QGridLayout(card)
        grid.setContentsMargins(14, 10, 14, 11)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        headers = block.get("headers", [])
        for col, header in enumerate(headers):
            lab = QLabel(header)
            lab.setObjectName("tableHead")
            lab.setWordWrap(True)
            grid.addWidget(lab, 0, col)
        for row_index, row in enumerate(block.get("rows", []), start=1):
            for col, cell in enumerate(row):
                lab = _label(str(cell), "tableCell")
                grid.addWidget(lab, row_index, col)
        for col in range(max(len(headers), 1)):
            grid.setColumnStretch(col, 1)
        return card

    def _build_nav(self, lesson: dict, seg: dict) -> QWidget:
        bar = QFrame()
        bar.setObjectName("lessonNav")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(2, 12, 2, 2)
        lay.setSpacing(8)

        prev_btn = _button("← 上一段")
        prev_btn.setEnabled(self.segment_index > 0)
        prev_btn.clicked.connect(self.prev_segment)
        lay.addWidget(prev_btn)

        self.continue_btn = _button("")
        style_primary(self.continue_btn)
        if not seg.get("ask"):
            self.ask_done = True
        self.continue_btn.setEnabled(self.ask_done)
        self.continue_btn.clicked.connect(self.continue_segment)
        lay.addWidget(self.continue_btn)

        ask_btn = _button("问刘老师", "orange")
        ask_btn.clicked.connect(self.ask_about_current)
        lay.addWidget(ask_btn)
        lay.addStretch(1)

        self._update_continue_text(lesson, seg)
        return bar

    def _update_continue_text(self, lesson: dict, seg: dict):
        if not hasattr(self, "continue_btn"):
            return
        last = self.segment_index >= len(lesson.get("segments", [])) - 1
        if lesson["id"] in self.completed and last:
            self.continue_btn.setText("下一课 →")
        elif last:
            self.continue_btn.setText("完成本节 ✓")
        else:
            self.continue_btn.setText("答完继续 →" if seg.get("ask") else "继续 →")

    def _on_ask_answered(self, correct: bool):
        self.ask_done = True
        if hasattr(self, "continue_btn"):
            self.continue_btn.setEnabled(True)

    def prev_segment(self):
        if self.segment_index <= 0:
            return
        self.open_lesson(self.current_id, self.segment_index - 1)

    def continue_segment(self):
        lesson = self.by_id.get(self.current_id)
        if not lesson:
            return
        segments = lesson.get("segments", [])
        if not self.ask_done:
            return
        last = self.segment_index >= len(segments) - 1
        if not last:
            self.open_lesson(self.current_id, self.segment_index + 1)
            return
        if lesson["id"] not in self.completed:
            self.completed.add(lesson["id"])
            self._save()
            self.update_progress()
            self._refresh_nav()
            self._render_lesson(lesson)
            return
        # 已完成：进入下一课
        index = self.lessons.index(lesson)
        if index < len(self.lessons) - 1:
            self.open_lesson(self.lessons[index + 1]["id"])

    def ask_about_current(self):
        lesson = self.by_id.get(self.current_id)
        if not lesson:
            return
        segs = lesson.get("segments", [])
        seg_title = segs[self.segment_index].get("title", "") if segs else ""
        question = (
            f"我在看系统语法第 {lesson['index']} 课《{lesson['title']}》的“{seg_title}”这一段。"
            f"本节目标是：{lesson.get('goal', '')} 请先用 2 个问题检查我是否真的理解，"
            "再补一个上海高考难度的特殊用法例句。不要整节重讲。"
        )
        self.ask_teacher.emit(question)
