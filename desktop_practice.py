# -*- coding: utf-8 -*-
"""抽词、默写、熟词僻义、翻译训练四个原生练习板块。"""
from __future__ import annotations

import html
import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QSizePolicy, QTextEdit, QVBoxLayout, QWidget,
)

from desktop_app import (
    BORDER, GREEN, INK, MUTED, ORANGE, RED, SURFACE, TEAL, TEAL_DARK, TEAL_SOFT,
    ApiClient, Card, EmptyState, PageHeading, RequestWorker, Segmented, StatTile,
    Store, clear_layout, make_chip, style_primary,
)


def norm_answer(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"\s+", " ", value)
    value = value.strip(" .,!?;:'\"“”‘’")
    return value


class OptionButton(QPushButton):
    def __init__(self, text: str, index: int, parent=None):
        super().__init__(text, parent)
        self.index = index
        self.setObjectName("option")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(38)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class PracticeBase(QWidget):
    def __init__(self, client: ApiClient, store: Store, parent=None):
        super().__init__(parent)
        self.client = client
        self.store = store
        self.worker = None
        self.workers = []
        self.current = None
        self.answered = False

    def make_header(self, eyebrow, title, subtitle):
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.addWidget(PageHeading(eyebrow, title, subtitle), 1)
        return head

    def update_stat_tiles(self, tiles):
        for tile, value in tiles:
            tile.set_value(value)

    def start_worker(self, fn, ok, fail=None):
        worker = RequestWorker(fn, self)
        self.workers.append(worker)
        worker.ok.connect(lambda result: self._worker_ok(worker, ok, result))
        worker.failed.connect(lambda message: self._worker_fail(worker, fail, message))
        worker.start()

    def _worker_ok(self, worker, callback, result):
        if worker in self.workers:
            self.workers.remove(worker)
        callback(result)

    def _worker_fail(self, worker, callback, message):
        if worker in self.workers:
            self.workers.remove(worker)
        if callback is not None:
            callback(message)
        else:
            self.show_error(message)

    def stop_workers(self):
        for worker in list(self.workers):
            try:
                worker.stop()
                if not worker.wait(300):
                    worker.terminate()
                    worker.wait(300)
            except Exception:
                pass
        self.workers.clear()

    def show_error(self, message: str):
        QMessageBox = __import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox
        QMessageBox.warning(self, "操作失败", message)


class WordLabPage(PracticeBase):
    def __init__(self, client, store, parent=None):
        super().__init__(client, store, parent)
        self.kind = "word"
        self.direction = "en2zh"
        self.last_ids = []
        self.option_buttons = []
        self.stats = store.stats("wordlab")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 25, 36, 22)
        outer.setSpacing(12)
        head = self.make_header(
            "WORD LAB · 抽词",
            "抽一个，答一个",
            "单词和词组分开抽；英→中四选一，中→英直接拼写。答完才显示出处。",
        )
        outer.addLayout(head)

        top = QHBoxLayout()
        top.setSpacing(7)
        self.t_correct = StatTile("今日正确", "0")
        self.t_streak = StatTile("连对", "0")
        self.t_best = StatTile("最佳连对", "0")
        for tile in (self.t_correct, self.t_streak, self.t_best):
            top.addWidget(tile)
        top.addStretch(1)
        outer.addLayout(top)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self.kind_seg = Segmented([("单词", "word"), ("词组", "phrase")])
        self.kind_seg.group.buttonClicked.connect(lambda _: self.change_kind())
        controls.addWidget(self.kind_seg)
        self.dir_seg = Segmented([("英 → 中", "en2zh"), ("中 → 英", "zh2en")])
        self.dir_seg.group.buttonClicked.connect(lambda _: self.change_direction())
        controls.addWidget(self.dir_seg)
        controls.addStretch(1)
        self.library_label = QLabel("词库加载中…")
        self.library_label.setObjectName("tiny")
        controls.addWidget(self.library_label)
        self.next_btn = QPushButton("换一题")
        self.next_btn.setObjectName("outline")
        self.next_btn.setCursor(Qt.PointingHandCursor)
        self.next_btn.clicked.connect(self.draw)
        controls.addWidget(self.next_btn)
        outer.addLayout(controls)

        self.card = Card()
        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(20, 18, 20, 18)
        self.card_layout.setSpacing(9)
        outer.addWidget(self.card, 1)

        self.render_loading("正在从词库抽题…")
        self.refresh_stats()
        self.load_library_stats()
        QTimer.singleShot(80, self.draw)

    def refresh_stats(self):
        s = self.store.stats("wordlab")
        self.stats = s
        self.t_correct.set_value(s["correct"])
        self.t_streak.set_value(s["streak"])
        self.t_best.set_value(s["best"])

    def load_library_stats(self):
        def ok(data):
            self.library_label.setText(f"词库 {data.get('words', 0)} 词 · {data.get('phrases', 0)} 词组")
        self.start_worker(lambda: self.client.get("/api/words/stats"), ok,
                          lambda msg: self.library_label.setText("词库未连接"))

    def change_kind(self):
        value = self.kind_seg.value()
        if value and value != self.kind:
            self.kind = value
            self.draw()

    def change_direction(self):
        value = self.dir_seg.value()
        if value and value != self.direction:
            self.direction = value
            self.draw()

    def render_loading(self, text: str):
        clear_layout(self.card_layout)
        label = QLabel(text)
        label.setObjectName("muted")
        label.setAlignment(Qt.AlignCenter)
        self.card_layout.addStretch(1)
        self.card_layout.addWidget(label)
        self.card_layout.addStretch(1)

    def draw(self):
        self.answered = False
        self.render_loading("正在从词库抽题…")
        params = {
            "direction": self.direction,
            "kind": self.kind,
            "exclude": ",".join(self.last_ids[-8:]),
        }
        self.start_worker(
            lambda: self.client.get("/api/words/draw", params=params, timeout=10),
            self.render_question,
            lambda msg: self.render_error(msg),
        )

    def render_error(self, message: str):
        clear_layout(self.card_layout)
        label = QLabel("⚠️ " + message)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {RED};")
        self.card_layout.addWidget(label)
        retry = QPushButton("重试")
        retry.setObjectName("outline")
        retry.clicked.connect(self.draw)
        self.card_layout.addWidget(retry, 0, Qt.AlignLeft)

    def render_question(self, data: dict):
        self.current = data
        self.answered = False
        self.last_ids.append(str(data.get("en", "")))
        clear_layout(self.card_layout)

        meta = QHBoxLayout()
        meta.setSpacing(6)
        meta.addWidget(make_chip("英 → 中" if self.direction == "en2zh" else "中 → 英"))
        meta.addWidget(make_chip("单词" if self.kind == "word" else "词组", "chipGrey"))
        if data.get("pos"):
            meta.addWidget(make_chip(data["pos"], "chipGrey"))
        meta.addStretch(1)
        src = QLabel(data.get("source", ""))
        src.setObjectName("tiny")
        meta.addWidget(src)
        self.card_layout.addLayout(meta)

        if self.direction == "en2zh":
            prompt = QLabel(data.get("en", ""))
            prompt.setObjectName("wordPrompt")
            prompt.setWordWrap(True)
            self.card_layout.addWidget(prompt)
            hint = QLabel("选出最接近的中文义项")
            hint.setObjectName("muted")
            self.card_layout.addWidget(hint)
            self.option_buttons = []
            for i, option in enumerate(data.get("options", [])):
                b = OptionButton(option, i)
                b.clicked.connect(lambda checked=False, idx=i: self.answer_option(idx))
                self.option_buttons.append(b)
                self.card_layout.addWidget(b)
        else:
            prompt = QLabel(data.get("prompt") or data.get("zh", ""))
            prompt.setObjectName("questionZh")
            prompt.setWordWrap(True)
            self.card_layout.addWidget(prompt)
            hint = QLabel("写出对应的英文，回车提交")
            hint.setObjectName("muted")
            self.card_layout.addWidget(hint)
            row = QHBoxLayout()
            self.answer_input = QLineEdit()
            self.answer_input.setPlaceholderText("在这里输入英文…")
            self.answer_input.returnPressed.connect(self.submit_spelling)
            row.addWidget(self.answer_input, 1)
            submit = QPushButton("提交")
            submit.setObjectName("primary")
            submit.clicked.connect(self.submit_spelling)
            row.addWidget(submit)
            self.card_layout.addLayout(row)

        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        self.card_layout.addWidget(self.feedback)
        self.source_line = QLabel("")
        self.source_line.setObjectName("sourceText")
        self.source_line.setWordWrap(True)
        self.card_layout.addWidget(self.source_line)
        self.card_layout.addStretch(1)

    def answer_option(self, idx: int):
        if self.answered or not self.current:
            return
        self.answered = True
        correct_idx = int(self.current.get("answerIndex", 0))
        for i, b in enumerate(self.option_buttons):
            b.setEnabled(False)
            if i == correct_idx:
                b.setObjectName("optionCorrect")
            elif i == idx:
                b.setObjectName("optionWrong")
            else:
                b.setObjectName("optionDim")
            b.style().unpolish(b)
            b.style().polish(b)
        correct = idx == correct_idx
        self.finish_answer(correct)

    def submit_spelling(self):
        if self.answered or not self.current:
            return
        value = self.answer_input.text().strip()
        if not value:
            return
        self.answered = True
        correct = norm_answer(value) == norm_answer(self.current.get("answer", ""))
        self.answer_input.setEnabled(False)
        self.finish_answer(correct, value)

    def finish_answer(self, correct: bool, shown: str = ""):
        s = self.store.stats("wordlab")
        s["total"] += 1
        if correct:
            s["correct"] += 1
            s["streak"] += 1
            s["best"] = max(s["best"], s["streak"])
        else:
            s["streak"] = 0
        self.store.set("wordlab", s)
        self.store.save()
        self.refresh_stats()
        if correct:
            self.feedback.setObjectName("feedbackGood")
            self.feedback.setText("✓ 答对了")
        else:
            self.feedback.setObjectName("feedbackBad")
            self.feedback.setText(f"✗ 正确答案：{self.current.get('answer') or self.current.get('zh')}")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        source = self.current.get("source", "")
        if self.direction == "en2zh":
            source = f"{self.current.get('en', '')} · {source}"
        self.source_line.setText(f"出处：{source}" if source else "")
        if not correct:
            btn = QPushButton("算我对")
            btn.setObjectName("ghost")
            btn.clicked.connect(self.mark_correct)
            self.card_layout.insertWidget(self.card_layout.count() - 1, btn, 0, Qt.AlignLeft)
        next_btn = QPushButton("下一题")
        next_btn.setObjectName("primary")
        next_btn.clicked.connect(self.draw)
        self.card_layout.insertWidget(self.card_layout.count() - 1, next_btn, 0, Qt.AlignLeft)

    def mark_correct(self):
        s = self.store.stats("wordlab")
        s["correct"] += 1
        s["streak"] += 1
        s["best"] = max(s["best"], s["streak"])
        self.store.set("wordlab", s)
        self.store.save()
        self.refresh_stats()
        self.feedback.setObjectName("feedbackGood")
        self.feedback.setText("✓ 已按你的判断记为答对")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)


class DictationPage(PracticeBase):
    def __init__(self, client, store, parent=None):
        super().__init__(client, store, parent)
        self.last_words = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 25, 36, 22)
        outer.setSpacing(12)
        outer.addLayout(self.make_header(
            "DICTATION · 默写",
            "看中文，把例句填完整",
            "模型从词库选词，现场造一个上海高考难度的例句；你填回被挖掉的词。",
        ))

        top = QHBoxLayout()
        top.setSpacing(7)
        self.t_correct = StatTile("今日正确", "0")
        self.t_streak = StatTile("连对", "0")
        self.t_best = StatTile("最佳连对", "0")
        for tile in (self.t_correct, self.t_streak, self.t_best):
            top.addWidget(tile)
        top.addStretch(1)
        self.next_btn = QPushButton("换一题")
        self.next_btn.setObjectName("outline")
        self.next_btn.clicked.connect(self.draw)
        top.addWidget(self.next_btn)
        outer.addLayout(top)

        self.card = Card()
        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(20, 18, 20, 18)
        self.card_layout.setSpacing(8)
        outer.addWidget(self.card, 1)
        self.refresh_stats()
        self.render_loading("正在让模型造句…")
        QTimer.singleShot(100, self.draw)

    def refresh_stats(self):
        s = self.store.stats("dictation")
        self.t_correct.set_value(s["correct"])
        self.t_streak.set_value(s["streak"])
        self.t_best.set_value(s["best"])

    def render_loading(self, text):
        clear_layout(self.card_layout)
        label = QLabel(text)
        label.setObjectName("muted")
        label.setAlignment(Qt.AlignCenter)
        self.card_layout.addStretch(1)
        self.card_layout.addWidget(label)
        self.card_layout.addStretch(1)

    def draw(self):
        self.answered = False
        self.render_loading("正在让模型造句… 需要几秒钟")
        params = {"kind": "word", "exclude": ",".join(self.last_words[-6:])}
        self.start_worker(
            lambda: self.client.get("/api/dictation/next", params=params, timeout=60),
            self.render_question,
            lambda msg: self.render_error(msg),
        )

    def render_error(self, message):
        clear_layout(self.card_layout)
        label = QLabel("⚠️ " + message)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {RED};")
        self.card_layout.addWidget(label)
        retry = QPushButton("重试")
        retry.setObjectName("outline")
        retry.clicked.connect(self.draw)
        self.card_layout.addWidget(retry, 0, Qt.AlignLeft)

    def render_question(self, data):
        self.current = data
        self.answered = False
        self.last_words.append(str(data.get("en", "")))
        clear_layout(self.card_layout)

        meta = QHBoxLayout()
        meta.addWidget(make_chip(data.get("pos") or "单词"))
        meta.addWidget(make_chip("例句填词", "chipGrey"))
        meta.addStretch(1)
        src = QLabel(data.get("source", ""))
        src.setObjectName("tiny")
        meta.addWidget(src)
        self.card_layout.addLayout(meta)

        zh = QLabel(data.get("zh", ""))
        zh.setObjectName("questionZh")
        zh.setWordWrap(True)
        self.card_layout.addWidget(zh)

        sentence = html.escape(data.get("sentence", ""))
        blank = (
            "<span style='border-bottom: 2px solid #0E5A49; padding: 0 18px;'>"
            "&nbsp;</span>"
        )
        sentence = sentence.replace("____", blank)
        sentence_label = QLabel(sentence)
        sentence_label.setTextFormat(Qt.RichText)
        sentence_label.setWordWrap(True)
        sentence_label.setStyleSheet(
            "font-family: Georgia, 'Times New Roman', serif; font-size: 16px; "
            f"line-height: 1.7; color: {INK};"
        )
        self.card_layout.addWidget(sentence_label)

        row = QHBoxLayout()
        self.answer_input = QLineEdit()
        self.answer_input.setPlaceholderText("填入缺失的英文单词…")
        self.answer_input.returnPressed.connect(self.submit)
        row.addWidget(self.answer_input, 1)
        submit = QPushButton("提交")
        submit.setObjectName("primary")
        submit.clicked.connect(self.submit)
        row.addWidget(submit)
        self.card_layout.addLayout(row)

        actions = QHBoxLayout()
        self.hint_btn = QPushButton("首字母提示")
        self.hint_btn.setObjectName("ghost")
        self.hint_btn.clicked.connect(self.show_hint)
        actions.addWidget(self.hint_btn)
        self.reveal_btn = QPushButton("看答案")
        self.reveal_btn.setObjectName("ghost")
        self.reveal_btn.clicked.connect(self.reveal)
        actions.addWidget(self.reveal_btn)
        actions.addStretch(1)
        self.card_layout.addLayout(actions)

        self.hint_label = QLabel("")
        self.hint_label.setObjectName("muted")
        self.hint_label.setWordWrap(True)
        self.card_layout.addWidget(self.hint_label)
        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        self.card_layout.addWidget(self.feedback)
        self.source_line = QLabel("")
        self.source_line.setObjectName("sourceText")
        self.source_line.setWordWrap(True)
        self.card_layout.addWidget(self.source_line)
        self.card_layout.addStretch(1)

    def show_hint(self):
        if self.current:
            self.hint_label.setText("提示：" + self.current.get("hint", ""))

    def reveal(self):
        if not self.current:
            return
        self.answered = True
        self.answer_input.setText(self.current.get("answer", ""))
        self.answer_input.setEnabled(False)
        self.feedback.setObjectName("feedbackBad")
        self.feedback.setText(f"答案：{self.current.get('answer')}  ·  完整句：{self.current.get('full_sentence', '')}")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.hint_label.setText("中文翻译：" + self.current.get("translation", ""))

    def submit(self):
        if self.answered or not self.current:
            return
        value = self.answer_input.text().strip()
        if not value:
            return
        self.answered = True
        correct = norm_answer(value) == norm_answer(self.current.get("answer", ""))
        self.answer_input.setEnabled(False)
        self.update_result(correct)

    def update_result(self, correct):
        s = self.store.stats("dictation")
        s["total"] += 1
        if correct:
            s["correct"] += 1
            s["streak"] += 1
            s["best"] = max(s["best"], s["streak"])
        else:
            s["streak"] = 0
        self.store.set("dictation", s)
        self.store.save()
        self.refresh_stats()
        if correct:
            self.feedback.setObjectName("feedbackGood")
            self.feedback.setText("✓ 填对了")
        else:
            self.feedback.setObjectName("feedbackBad")
            self.feedback.setText(f"✗ 正确答案：{self.current.get('answer')}")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.hint_label.setText("中文翻译：" + self.current.get("translation", ""))
        self.source_line.setText(f"出处：{self.current.get('source', '')}")
        if not correct:
            btn = QPushButton("算我对")
            btn.setObjectName("ghost")
            btn.clicked.connect(self.mark_correct)
            self.card_layout.insertWidget(self.card_layout.count() - 1, btn, 0, Qt.AlignLeft)
        nxt = QPushButton("下一题")
        nxt.setObjectName("primary")
        nxt.clicked.connect(self.draw)
        self.card_layout.insertWidget(self.card_layout.count() - 1, nxt, 0, Qt.AlignLeft)

    def mark_correct(self):
        s = self.store.stats("dictation")
        s["correct"] += 1
        s["streak"] += 1
        s["best"] = max(s["best"], s["streak"])
        self.store.set("dictation", s)
        self.store.save()
        self.refresh_stats()
        self.feedback.setObjectName("feedbackGood")
        self.feedback.setText("✓ 已记为答对")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)


class RarePage(PracticeBase):
    def __init__(self, client, store, parent=None):
        super().__init__(client, store, parent)
        self.mode = "check"
        self.last_words = []
        self.option_buttons = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 25, 36, 22)
        outer.setSpacing(12)
        outer.addLayout(self.make_header(
            "RARE SENSE · 熟词僻义",
            "认识它，更要认识它的另一半",
            "471 条熟词僻义，全部可抽查；435 条有干净原文例句，可做默写。",
        ))

        top = QHBoxLayout()
        top.setSpacing(7)
        self.t_correct = StatTile("今日正确", "0")
        self.t_streak = StatTile("连对", "0")
        self.t_best = StatTile("最佳连对", "0")
        for tile in (self.t_correct, self.t_streak, self.t_best):
            top.addWidget(tile)
        top.addStretch(1)
        self.library_label = QLabel("题库加载中…")
        self.library_label.setObjectName("tiny")
        top.addWidget(self.library_label)
        self.next_btn = QPushButton("换一题")
        self.next_btn.setObjectName("outline")
        self.next_btn.clicked.connect(self.draw)
        top.addWidget(self.next_btn)
        outer.addLayout(top)

        controls = QHBoxLayout()
        self.mode_seg = Segmented([("抽查四选一", "check"), ("例句默写", "dictation")])
        self.mode_seg.group.buttonClicked.connect(lambda _: self.change_mode())
        controls.addWidget(self.mode_seg)
        controls.addStretch(1)
        outer.addLayout(controls)

        self.card = Card()
        self.card_layout = QVBoxLayout(self.card)
        self.card_layout.setContentsMargins(20, 18, 20, 18)
        self.card_layout.setSpacing(8)
        outer.addWidget(self.card, 1)

        self.refresh_stats()
        self.load_library_stats()
        self.render_loading("正在抽一条熟词僻义…")
        QTimer.singleShot(80, self.draw)

    def refresh_stats(self):
        s = self.store.stats("rare")
        self.t_correct.set_value(s["correct"])
        self.t_streak.set_value(s["streak"])
        self.t_best.set_value(s["best"])

    def load_library_stats(self):
        def ok(data):
            self.library_label.setText(f"题库 {data.get('count', 0)} · 可默写 {data.get('dictation', 0)}")
        self.start_worker(lambda: self.client.get("/api/rare/stats"), ok,
                          lambda msg: self.library_label.setText("题库未连接"))

    def change_mode(self):
        value = self.mode_seg.value()
        if value and value != self.mode:
            self.mode = value
            self.draw()

    def render_loading(self, text):
        clear_layout(self.card_layout)
        label = QLabel(text)
        label.setObjectName("muted")
        label.setAlignment(Qt.AlignCenter)
        self.card_layout.addStretch(1)
        self.card_layout.addWidget(label)
        self.card_layout.addStretch(1)

    def draw(self):
        self.answered = False
        self.render_loading("正在抽题…")
        params = {"mode": self.mode, "exclude": ",".join(self.last_words[-8:])}
        self.start_worker(
            lambda: self.client.get("/api/rare/question", params=params, timeout=10),
            self.render_question,
            lambda msg: self.render_error(msg),
        )

    def render_error(self, message):
        clear_layout(self.card_layout)
        label = QLabel("⚠️ " + message)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {RED};")
        self.card_layout.addWidget(label)
        retry = QPushButton("重试")
        retry.setObjectName("outline")
        retry.clicked.connect(self.draw)
        self.card_layout.addWidget(retry, 0, Qt.AlignLeft)

    def render_question(self, data):
        self.current = data
        self.answered = False
        self.last_words.append(str(data.get("en", "")))
        clear_layout(self.card_layout)

        meta = QHBoxLayout()
        meta.addWidget(make_chip("抽查" if self.mode == "check" else "默写"))
        meta.addWidget(make_chip("熟词僻义", "chipGrey"))
        meta.addStretch(1)
        page = data.get("page")
        src = f"{data.get('source', '')}" + (f" · p.{page}" if page else "")
        src_label = QLabel(src)
        src_label.setObjectName("tiny")
        meta.addWidget(src_label)
        self.card_layout.addLayout(meta)

        word = QLabel(data.get("en", ""))
        word.setObjectName("wordPrompt")
        word.setWordWrap(True)
        self.card_layout.addWidget(word)

        common = QLabel("常见义：" + data.get("common", ""))
        common.setObjectName("muted")
        common.setWordWrap(True)
        self.card_layout.addWidget(common)

        if self.mode == "check":
            prompt = QLabel("它的僻义是哪一个？")
            prompt.setObjectName("questionZh")
            self.card_layout.addWidget(prompt)
            self.option_buttons = []
            for i, option in enumerate(data.get("options", [])):
                b = OptionButton(option, i)
                b.clicked.connect(lambda checked=False, idx=i: self.answer_option(idx))
                self.option_buttons.append(b)
                self.card_layout.addWidget(b)
        else:
            rare = QLabel("僻义：" + data.get("rare", ""))
            rare.setObjectName("questionZh")
            rare.setWordWrap(True)
            self.card_layout.addWidget(rare)
            sentence = html.escape(data.get("sentence", ""))
            blank = (
                "<span style='border-bottom: 2px solid #0E5A49; padding: 0 18px;'>"
                "&nbsp;</span>"
            )
            sentence = sentence.replace("____", blank)
            sentence_label = QLabel(sentence)
            sentence_label.setTextFormat(Qt.RichText)
            sentence_label.setWordWrap(True)
            sentence_label.setStyleSheet(
                "font-family: Georgia, 'Times New Roman', serif; font-size: 16px; "
                f"line-height: 1.7; color: {INK};"
            )
            self.card_layout.addWidget(sentence_label)
            row = QHBoxLayout()
            self.answer_input = QLineEdit()
            self.answer_input.setPlaceholderText("填回被挖掉的英文词…")
            self.answer_input.returnPressed.connect(self.submit)
            row.addWidget(self.answer_input, 1)
            submit = QPushButton("提交")
            submit.setObjectName("primary")
            submit.clicked.connect(self.submit)
            row.addWidget(submit)
            self.card_layout.addLayout(row)
            actions = QHBoxLayout()
            hint_btn = QPushButton("首字母提示")
            hint_btn.setObjectName("ghost")
            hint_btn.clicked.connect(lambda: self.hint_label.setText("提示：" + data.get("hint", "")))
            actions.addWidget(hint_btn)
            reveal_btn = QPushButton("看答案")
            reveal_btn.setObjectName("ghost")
            reveal_btn.clicked.connect(self.reveal)
            actions.addWidget(reveal_btn)
            actions.addStretch(1)
            self.card_layout.addLayout(actions)
            self.hint_label = QLabel("")
            self.hint_label.setObjectName("muted")
            self.hint_label.setWordWrap(True)
            self.card_layout.addWidget(self.hint_label)

        self.feedback = QLabel("")
        self.feedback.setWordWrap(True)
        self.card_layout.addWidget(self.feedback)
        self.extra = QLabel("")
        self.extra.setObjectName("muted")
        self.extra.setWordWrap(True)
        self.card_layout.addWidget(self.extra)
        self.card_layout.addStretch(1)

    def answer_option(self, idx):
        if self.answered or not self.current:
            return
        self.answered = True
        correct_idx = int(self.current.get("answerIndex", 0))
        for i, b in enumerate(self.option_buttons):
            b.setEnabled(False)
            if i == correct_idx:
                b.setObjectName("optionCorrect")
            elif i == idx:
                b.setObjectName("optionWrong")
            else:
                b.setObjectName("optionDim")
            b.style().unpolish(b)
            b.style().polish(b)
        self.update_result(idx == correct_idx)

    def submit(self):
        if self.answered or not self.current:
            return
        value = self.answer_input.text().strip()
        if not value:
            return
        self.answered = True
        self.answer_input.setEnabled(False)
        self.update_result(norm_answer(value) == norm_answer(self.current.get("answer", "")))

    def reveal(self):
        if not self.current:
            return
        self.answered = True
        self.answer_input.setText(self.current.get("answer", ""))
        self.answer_input.setEnabled(False)
        self.feedback.setObjectName("feedbackBad")
        self.feedback.setText(f"答案：{self.current.get('answer')}  ·  {self.current.get('example', '')}")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)

    def update_result(self, correct):
        s = self.store.stats("rare")
        s["total"] += 1
        if correct:
            s["correct"] += 1
            s["streak"] += 1
            s["best"] = max(s["best"], s["streak"])
        else:
            s["streak"] = 0
        self.store.set("rare", s)
        self.store.save()
        self.refresh_stats()
        if correct:
            self.feedback.setObjectName("feedbackGood")
            self.feedback.setText("✓ 答对了")
        else:
            answer = self.current.get("answer") or self.current.get("rare")
            self.feedback.setObjectName("feedbackBad")
            self.feedback.setText(f"✗ 正确义项 / 答案：{answer}")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        if self.mode == "check":
            self.extra.setText("原文例句：" + self.current.get("example", ""))
        else:
            self.extra.setText("原文例句：" + self.current.get("full_sentence", ""))
        if not correct:
            btn = QPushButton("算我对")
            btn.setObjectName("ghost")
            btn.clicked.connect(self.mark_correct)
            self.card_layout.insertWidget(self.card_layout.count() - 1, btn, 0, Qt.AlignLeft)
        nxt = QPushButton("下一题")
        nxt.setObjectName("primary")
        nxt.clicked.connect(self.draw)
        self.card_layout.insertWidget(self.card_layout.count() - 1, nxt, 0, Qt.AlignLeft)

    def mark_correct(self):
        s = self.store.stats("rare")
        s["correct"] += 1
        s["streak"] += 1
        s["best"] = max(s["best"], s["streak"])
        self.store.set("rare", s)
        self.store.save()
        self.refresh_stats()
        self.feedback.setObjectName("feedbackGood")
        self.feedback.setText("✓ 已记为答对")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)


class TranslationPage(PracticeBase):
    def __init__(self, client, store, parent=None):
        super().__init__(client, store, parent)
        self.current = None
        self.feedback_data = None
        self.stats = store.stats("translab")
        self.answer_input = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 25, 36, 18)
        outer.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(PageHeading(
            "TRANSLATION LAB · 译练",
            "先自己译，再让老师改",
            "程序出中文，你写英文；提交后老师按得分点修改、打分，并给出参考译文。",
        ), 1)
        head.addStretch(0)
        outer.addLayout(head)

        top = QHBoxLayout()
        top.setSpacing(7)
        self.t_total = StatTile("今日完成", "0")
        self.t_avg = StatTile("平均分", "—")
        self.t_best = StatTile("最高分", "—")
        for tile in (self.t_total, self.t_avg, self.t_best):
            top.addWidget(tile)
        top.addStretch(1)
        self.count_label = QLabel("题库加载中…")
        self.count_label.setObjectName("tiny")
        top.addWidget(self.count_label)
        outer.addLayout(top)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(0, 2, 8, 8)
        self.content_layout.setSpacing(12)
        self.q_card = Card()
        self.q_layout = QVBoxLayout(self.q_card)
        self.q_layout.setContentsMargins(20, 18, 20, 18)
        self.q_layout.setSpacing(8)
        self.fb_card = Card()
        self.fb_layout = QVBoxLayout(self.fb_card)
        self.fb_layout.setContentsMargins(20, 18, 20, 18)
        self.fb_layout.setSpacing(9)
        self.fb_card.hide()
        self.content_layout.addWidget(self.q_card)
        self.content_layout.addWidget(self.fb_card)
        self.content_layout.addStretch(1)
        self.scroll.setWidget(self.content)
        outer.addWidget(self.scroll, 1)

        self.refresh_stats()
        self.load_stats()
        self.render_empty()
        QTimer.singleShot(80, self.on_show)

    def refresh_stats(self):
        s = self.store.stats("translab")
        self.stats = s
        self.t_total.set_value(s["total"])
        if s["total"]:
            self.t_avg.set_value(f"{s['score_sum'] / s['total']:.1f}")
            self.t_best.set_value(f"{s['best_score']:.1f}")
        else:
            self.t_avg.set_value("—")
            self.t_best.set_value("—")

    def load_stats(self):
        def ok(data):
            self.count_label.setText(
                f"题库 {data.get('count', 0)} 条 · 满分 {data.get('max_score', 5)} 分"
            )
            if self.current is None:
                self.draw()
        self.start_worker(
            lambda: self.client.get("/api/translab/stats", timeout=8),
            ok,
            lambda msg: self.count_label.setText("题库未连接"),
        )

    def clear_q(self):
        clear_layout(self.q_layout)

    def render_loading(self, text="正在出题…"):
        self.clear_q()
        label = QLabel(text)
        label.setObjectName("muted")
        label.setAlignment(Qt.AlignCenter)
        self.q_layout.addStretch(1)
        self.q_layout.addWidget(label)
        self.q_layout.addStretch(1)

    def render_empty(self):
        self.clear_q()
        empty = EmptyState(
            "译", "先自己译，再让老师改",
            "程序出一句上海高考风格的中文，你先译；提交后老师给你修改版和得分点。",
            "开始一句翻译",
        )
        empty.button.clicked.connect(self.draw)
        style_primary(empty.button)
        self.q_layout.addWidget(empty)

    def on_show(self):
        if self.current is None and not self.workers:
            self.draw()

    def draw(self):
        self.feedback_data = None
        self.fb_card.hide()
        self.render_loading("正在出题…")
        exclude = self.current.get("id") if self.current else ""
        self.start_worker(
            lambda: self.client.get("/api/translab/question",
                                    params={"exclude": exclude or ""}, timeout=10),
            self.render_question,
            lambda msg: self.render_question_error(msg),
        )

    def render_question_error(self, message):
        self.clear_q()
        label = QLabel("⚠️ " + message)
        label.setWordWrap(True)
        label.setStyleSheet(f"color: {RED};")
        self.q_layout.addWidget(label)
        retry = QPushButton("重试")
        retry.setObjectName("outline")
        retry.clicked.connect(self.draw)
        self.q_layout.addWidget(retry, 0, Qt.AlignLeft)

    def render_question(self, data):
        self.current = data
        self.feedback_data = None
        self.fb_card.hide()
        self.clear_q()

        meta = QHBoxLayout()
        meta.setSpacing(6)
        meta.addWidget(make_chip("老师出题 · PROMPT"))
        if data.get("topic"):
            meta.addWidget(make_chip(data["topic"], "chipGrey"))
        if data.get("difficulty"):
            meta.addWidget(make_chip(data["difficulty"], "chipOrange"))
        meta.addStretch(1)
        src = QLabel(data.get("source", ""))
        src.setObjectName("tiny")
        meta.addWidget(src)
        self.q_layout.addLayout(meta)

        zh = QLabel(data.get("zh", ""))
        zh.setObjectName("questionZh")
        zh.setWordWrap(True)
        self.q_layout.addWidget(zh)

        points = data.get("points") or []
        if points:
            plabel = QLabel("得分点：" + "  ·  ".join(str(p) for p in points))
            plabel.setObjectName("chipGrey")
            plabel.setWordWrap(True)
            self.q_layout.addWidget(plabel)
        if data.get("hint"):
            hint = QLabel("提示：" + data["hint"])
            hint.setObjectName("muted")
            hint.setWordWrap(True)
            self.q_layout.addWidget(hint)

        self.answer_input = QTextEdit()
        self.answer_input.setPlaceholderText("在这里写你的英文译文…")
        self.answer_input.setFixedHeight(92)
        self.q_layout.addWidget(self.answer_input)

        row = QHBoxLayout()
        self.grade_btn = QPushButton("提交，让老师改")
        self.grade_btn.setObjectName("primary")
        self.grade_btn.setCursor(Qt.PointingHandCursor)
        self.grade_btn.clicked.connect(self.submit)
        style_primary(self.grade_btn)
        row.addWidget(self.grade_btn)
        next_btn = QPushButton("换一题")
        next_btn.setObjectName("outline")
        next_btn.clicked.connect(self.draw)
        row.addWidget(next_btn)
        row.addStretch(1)
        self.grade_status = QLabel("")
        self.grade_status.setObjectName("muted")
        row.addWidget(self.grade_status)
        self.q_layout.addLayout(row)
        self.q_layout.addStretch(1)

    def submit(self):
        if not self.current or self.answer_input is None:
            return
        answer = self.answer_input.toPlainText().strip()
        if not answer:
            self.grade_status.setText("先写一版译文，再提交。")
            return
        self.grade_btn.setEnabled(False)
        self.grade_btn.setText("老师正在改…")
        self.grade_status.setText("正在按得分点批改，请稍等…")
        payload = {"id": self.current.get("id", ""), "answer": answer}
        self.start_worker(
            lambda: self.client.post("/api/translab/grade", payload, timeout=240),
            self.render_feedback,
            self.grade_failed,
        )

    def grade_failed(self, message):
        if hasattr(self, "grade_btn"):
            self.grade_btn.setEnabled(True)
            self.grade_btn.setText("提交，让老师改")
        self.grade_status.setText("批改失败：" + message)
        QMessageBox = __import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox
        QMessageBox.warning(self, "批改失败", message)

    def render_feedback(self, data):
        self.feedback_data = data
        if hasattr(self, "grade_btn"):
            self.grade_btn.setEnabled(True)
            self.grade_btn.setText("提交，让老师改")
        score = float(data.get("score", 0) or 0)
        level = data.get("level", "")
        self.grade_status.setText(f"批改完成：{score:g} / 5 · {level}")

        s = self.store.stats("translab")
        s["total"] += 1
        s["score_sum"] += score
        s["best_score"] = max(s["best_score"], score)
        self.store.set("translab", s)
        self.store.save()
        self.refresh_stats()

        clear_layout(self.fb_layout)
        head = QHBoxLayout()
        score_label = QLabel(f"{score:g}")
        score_label.setObjectName("scoreBig")
        head.addWidget(score_label)
        max_label = QLabel("/ 5")
        max_label.setObjectName("muted")
        head.addWidget(max_label, 0, Qt.AlignBottom)
        level_label = QLabel("· " + level)
        level_label.setObjectName("feedbackGood")
        head.addWidget(level_label, 0, Qt.AlignBottom)
        head.addStretch(1)
        self.fb_layout.addLayout(head)

        self.fb_layout.addWidget(self._subhead("你的译文", "STUDENT"))
        student = QLabel(data.get("student", ""))
        student.setWordWrap(True)
        student.setStyleSheet(f"color: {MUTED}; line-height: 1.6;")
        self.fb_layout.addWidget(student)

        corrected = QLabel(data.get("corrected", ""))
        corrected.setWordWrap(True)
        corrected.setStyleSheet(
            f"background: {TEAL_SOFT}; color: {TEAL_DARK}; border-radius: 9px; "
            "padding: 11px 13px; font-family: Georgia, serif; font-size: 14px;"
        )
        self.fb_layout.addWidget(self._subhead("修改后的译文", "CORRECTED"))
        self.fb_layout.addWidget(corrected)

        self.fb_layout.addWidget(self._subhead("参考译文", "REFERENCE"))
        ref = QLabel(data.get("reference", ""))
        ref.setWordWrap(True)
        ref.setStyleSheet("font-family: Georgia, serif; font-size: 13px;")
        self.fb_layout.addWidget(ref)

        changes = data.get("changes") or []
        errors = data.get("errors") or []
        if changes or errors:
            self.fb_layout.addWidget(hline_local())
            if changes:
                self.fb_layout.addWidget(self._subhead("修改点", "CHANGES"))
                for item in changes:
                    self.fb_layout.addWidget(self._bullet(str(item)))
            if errors:
                self.fb_layout.addWidget(self._subhead("主要问题", "ISSUES"))
                for item in errors:
                    self.fb_layout.addWidget(self._bullet(str(item)))

        comment = data.get("comment", "")
        if comment:
            note = QLabel(comment)
            note.setWordWrap(True)
            note.setStyleSheet(
                f"color: {MUTED}; background: {SURFACE}; border-left: 3px solid {TEAL}; "
                "padding: 8px 10px;"
            )
            self.fb_layout.addWidget(note)

        actions = QHBoxLayout()
        next_btn = QPushButton("下一题")
        next_btn.setObjectName("primary")
        next_btn.clicked.connect(self.draw)
        style_primary(next_btn)
        actions.addWidget(next_btn)
        retry_btn = QPushButton("用修改版再练")
        retry_btn.setObjectName("outline")
        retry_btn.clicked.connect(self.use_corrected)
        actions.addWidget(retry_btn)
        actions.addStretch(1)
        self.fb_layout.addLayout(actions)
        self.fb_card.show()
        QTimer.singleShot(0, lambda: self.scroll.verticalScrollBar().setValue(
            self.scroll.verticalScrollBar().maximum()
        ))

    def _subhead(self, label: str, tag: str):
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(7)
        t = QLabel(label)
        t.setStyleSheet(f"color: {TEAL}; font-size: 10px; font-weight: 700;")
        g = QLabel(tag)
        g.setObjectName("tiny")
        lay.addWidget(t)
        lay.addWidget(g)
        lay.addStretch(1)
        return w

    def _bullet(self, text: str):
        l = QLabel("· " + text)
        l.setWordWrap(True)
        l.setStyleSheet(f"color: {MUTED}; padding-left: 4px;")
        return l

    def use_corrected(self):
        if not self.feedback_data or self.answer_input is None:
            return
        self.answer_input.setPlainText(self.feedback_data.get("corrected", ""))
        self.answer_input.setFocus()
        self.grade_status.setText("已把修改版放回输入框，可以直接再改一遍。")


def hline_local():
    line = QFrame()
    line.setFrameShape(QFrame.HLine)
    line.setStyleSheet(f"color: {BORDER}; background: {BORDER}; max-height: 1px;")
    return line

