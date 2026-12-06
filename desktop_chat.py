# -*- coding: utf-8 -*-
"""聊天分区：原生消息流 + SSE 流式回答。"""
from __future__ import annotations

import json
import re

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
    QTextEdit, QVBoxLayout, QWidget,
)

from desktop_app import (
    BORDER, INK, MUTED, ORANGE, SURFACE, TEAL, ApiClient, Card, ChatWorker,
    EmptyState, MessageRow, PageHeading, Store, clear_layout, style_primary,
)


class ComposerEdit(QTextEdit):
    submitted = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and (event.modifiers() & Qt.ControlModifier):
            self.submitted.emit()
            return
        super().keyPressEvent(event)


class ChatPage(QWidget):
    # 上下文压缩：不是每轮都压，只有对话变长/变重时才把前文压成摘要。
    COMPACT_AFTER_MESSAGES = 10
    COMPACT_AFTER_CHARS = 7000
    KEEP_RECENT = 6
    SUMMARY_LIMIT = 1600

    def __init__(self, board: dict, client: ApiClient, store: Store, parent=None):
        super().__init__(parent)
        self.board = board
        self.client = client
        self.store = store
        self.worker = None
        self.current_bubble = None
        self.current_text = ""
        self.current_row = None
        self.empty = None
        self.history = []
        self.summary = ""
        self._compressed_this_turn = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(36, 25, 36, 22)
        outer.setSpacing(13)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.addWidget(PageHeading(
            board["eyebrow"], board["title"], board["subtitle"]
        ), 1)
        self.new_btn = QPushButton("清空对话")
        self.new_btn.setObjectName("outline")
        self.new_btn.setCursor(Qt.PointingHandCursor)
        self.new_btn.clicked.connect(self.new_chat)
        head.addWidget(self.new_btn, 0, Qt.AlignTop)
        outer.addLayout(head)

        quick = QHBoxLayout()
        quick.setContentsMargins(0, 0, 0, 0)
        quick.setSpacing(6)
        for prompt in board.get("prompts", []):
            b = QPushButton(prompt)
            b.setObjectName("chipBtn")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda checked=False, p=prompt: self.fill_prompt(p))
            quick.addWidget(b)
        quick.addStretch(1)
        outer.addLayout(quick)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.msg_host = QWidget()
        self.msg_layout = QVBoxLayout(self.msg_host)
        self.msg_layout.setContentsMargins(0, 4, 7, 4)
        self.msg_layout.setSpacing(10)
        self.msg_layout.addStretch(1)
        self.scroll.setWidget(self.msg_host)
        outer.addWidget(self.scroll, 1)

        self.composer = QFrame()
        self.composer.setObjectName("composer")
        comp_lay = QHBoxLayout(self.composer)
        comp_lay.setContentsMargins(12, 9, 10, 9)
        comp_lay.setSpacing(9)
        self.input = ComposerEdit()
        self.input.setPlaceholderText(board.get("placeholder", "把问题写给刘老师…… Ctrl+Enter 发送"))
        self.input.setFixedHeight(66)
        self.input.setStyleSheet(
            f"QTextEdit {{ background: transparent; border: none; padding: 2px; color: {INK}; }}"
        )
        self.input.submitted.connect(self.send)
        comp_lay.addWidget(self.input, 1)
        self.send_btn = QPushButton("发给刘老师")
        self.send_btn.setObjectName("primary")
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setMinimumHeight(36)
        self.send_btn.clicked.connect(self.send)
        style_primary(self.send_btn)
        comp_lay.addWidget(self.send_btn, 0, Qt.AlignBottom)
        outer.addWidget(self.composer)

        self.status = QLabel("模型 API 未连接时也能打开各练习板块；聊天会提示连接失败。")
        self.status.setObjectName("tiny")
        outer.addWidget(self.status)

        self.load_history()

    # ---------------------------------------------------------- 消息
    def _remove_empty(self):
        if self.empty is not None:
            self.empty.setParent(None)
            self.empty.deleteLater()
            self.empty = None

    def _show_empty(self):
        self._remove_empty()
        self.empty = EmptyState(
            self.board.get("icon", "问"),
            self.board.get("empty_title", "先从一句话开始"),
            self.board.get("empty_sub", "你可以直接问，也可以点上面的快捷问题。"),
        )
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, self.empty)

    def add_row(self, role: str, text: str):
        self._remove_empty()
        row = MessageRow(role, text)
        row.bubble.setMaximumWidth(760 if role != "user" else 620)
        self.msg_layout.insertWidget(self.msg_layout.count() - 1, row)
        QTimer.singleShot(0, self.scroll_to_bottom)
        return row

    def scroll_to_bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def load_history(self):
        key = "chats"
        chats = self.store.get(key, {})
        self.history = chats.get(self.board["key"], []) if isinstance(chats, dict) else []
        summaries = self.store.get("summaries", {})
        self.summary = summaries.get(self.board["key"], "") if isinstance(summaries, dict) else ""
        self.clear_messages(show_empty=False)
        if self.history:
            for m in self.history[-40:]:
                if m.get("role") in ("user", "assistant"):
                    self.add_row(m["role"], m.get("content", ""))
        if not self.history:
            self._show_empty()
        if self.summary:
            self.status.setText("已载入前文摘要；继续追问时会自动带上压缩后的上下文。")
        QTimer.singleShot(30, self.scroll_to_bottom)

    def save_history(self):
        chats = self.store.get("chats", {})
        if not isinstance(chats, dict):
            chats = {}
        chats[self.board["key"]] = self.history[-60:]
        self.store.set("chats", chats)
        summaries = self.store.get("summaries", {})
        if not isinstance(summaries, dict):
            summaries = {}
        if self.summary:
            summaries[self.board["key"]] = self.summary[-self.SUMMARY_LIMIT:]
        else:
            summaries.pop(self.board["key"], None)
        self.store.set("summaries", summaries)
        self.store.save()

    def compact_context(self):
        """把前文压成短摘要；界面里的完整消息不删除，只压缩发给模型的上下文。"""
        total_chars = sum(len(str(m.get("content", ""))) for m in self.history)
        if len(self.history) <= self.COMPACT_AFTER_MESSAGES and total_chars <= self.COMPACT_AFTER_CHARS:
            return False
        older = [
            m for m in self.history[:-self.KEEP_RECENT]
            if m.get("role") in ("user", "assistant") and str(m.get("content", "")).strip()
        ]
        if not older:
            return False
        lines = []
        for m in older[-24:]:
            text = re.sub(r"\s+", " ", str(m.get("content", ""))).strip()
            if not text:
                continue
            if m.get("role") == "user":
                lines.append("学生问：" + text[:120])
            else:
                lines.append("老师答：" + text[:160])
        fresh = "；".join(lines)
        prior = self.summary.strip()
        if prior and prior not in fresh:
            fresh = prior + "；" + fresh
        fresh = fresh[-self.SUMMARY_LIMIT:]
        if fresh == self.summary:
            return False
        self.summary = fresh
        return True

    def clear_messages(self, show_empty=True):
        while self.msg_layout.count() > 1:
            item = self.msg_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self.empty = None
        if show_empty:
            self._show_empty()

    def fill_prompt(self, prompt: str):
        self.input.setPlainText(prompt)
        self.input.setFocus()
        cursor = self.input.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.input.setTextCursor(cursor)

    def new_chat(self):
        if self.worker is not None:
            try:
                self.worker.stop()
            except Exception:
                pass
            self.worker = None
        self.history = []
        self.summary = ""
        self._compressed_this_turn = False
        self.save_history()
        self.clear_messages(show_empty=True)
        self.status.setText("已清空本分区的对话，也清除了前文摘要。")

    # ---------------------------------------------------------- 发送
    def send(self):
        if self.worker is not None:
            return
        text = self.input.toPlainText().strip()
        if not text:
            return
        self.input.clear()
        self.history.append({"role": "user", "content": text})
        self.add_row("user", text)
        row = self.add_row("assistant", " ")
        self.current_row = row
        self.current_bubble = row.bubble
        self.current_text = ""
        self.current_bubble.set_plain("正在思考…")
        self.send_btn.setEnabled(False)
        self.send_btn.setText("老师正在写…")
        self._compressed_this_turn = self.compact_context()
        self.status.setText(
            "上下文较长，已压缩前文；最近 6 条保留原样。" if self._compressed_this_turn
            else "刘老师正在检索资料并回答……"
        )

        messages = [{"role": m["role"], "content": m["content"]} for m in self.history[-6:]]
        payload = {
            "messages": messages,
            "summary": self.summary,
            "mode": self.board.get("mode", "teach"),
            "board": self.board.get("board", self.board["key"]),
            "temperature": 0.6,
            "max_tokens": 1600,
        }
        self.worker = ChatWorker(self.client.base, payload, self)
        self.worker.sources.connect(self.on_sources)
        self.worker.delta.connect(self.on_delta)
        self.worker.done.connect(self.on_done)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    def on_sources(self, sources):
        if self.current_bubble is not None:
            self.current_bubble.set_sources(sources)

    def on_delta(self, text):
        if not text:
            return
        self.current_text += text
        if self.current_bubble is not None:
            self.current_bubble.append_markdown(self.current_text)
        QTimer.singleShot(0, self.scroll_to_bottom)

    def on_done(self, meta):
        if self.current_bubble is None:
            return
        if not self.current_text.strip():
            self.current_text = "（模型没有返回内容。）"
            self.current_bubble.set_plain(self.current_text)
        else:
            self.current_bubble.append_markdown(self.current_text)
        seconds = meta.get("seconds")
        tok_s = meta.get("tok_s")
        bits = []
        if seconds is not None:
            bits.append(f"{seconds}s")
        if tok_s:
            bits.append(f"{tok_s} tok/s")
        self.current_bubble.meta.setText(" · ".join(bits))
        self.history.append({"role": "assistant", "content": self.current_text})
        self.save_history()
        self.finish_stream()
        if self.summary:
            self.status.setText("回答完成 · 前文已压缩为摘要，最近 6 条保留原样。")
        else:
            self.status.setText("回答完成。Ctrl+Enter 继续追问。")

    def on_failed(self, message):
        if self.current_bubble is not None:
            self.current_bubble.set_plain("⚠️ " + message)
        self.finish_stream()
        self.status.setText("连接失败。请检查右上角模型状态，或打开设置面板。")

    def finish_stream(self):
        self.worker = None
        self.current_bubble = None
        self.current_row = None
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发给刘老师")
        QTimer.singleShot(0, self.scroll_to_bottom)

    def on_show(self):
        self.input.setFocus()

    def stop_workers(self):
        if self.worker is not None:
            try:
                self.worker.stop()
                if not self.worker.wait(300):
                    self.worker.terminate()
                    self.worker.wait(300)
            except Exception:
                pass
            self.worker = None
