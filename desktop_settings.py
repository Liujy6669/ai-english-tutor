# -*- coding: utf-8 -*-
"""设置面板：配置模型 API，测试连通性，保存到 config.json。"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QVBoxLayout, QWidget,
)

from desktop_app import BORDER, INK, MUTED, ORANGE, SURFACE, TEAL, ApiClient, Card, RequestWorker


class SettingsDialog(QDialog):
    saved = Signal()

    def __init__(self, client: ApiClient, parent=None):
        super().__init__(parent)
        self.client = client
        self.worker = None
        self.setWindowTitle("设置 · 模型 API")
        self.setModal(True)
        self.resize(660, 560)
        self.setMinimumWidth(600)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 22, 26, 20)
        outer.setSpacing(12)

        eyebrow = QLabel("SETTINGS · 模型 API")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("把刘老师接到你的模型上")
        title.setObjectName("pageTitle")
        sub = QLabel(
            "软件启动时只启动自己的内部服务，不会拉起本地模型。填写本地 llama-server 或任意 OpenAI-compatible 服务即可。"
        )
        sub.setObjectName("pageSub")
        sub.setWordWrap(True)
        outer.addWidget(eyebrow)
        outer.addWidget(title)
        outer.addWidget(sub)

        card = Card()
        form = QVBoxLayout(card)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)

        self.base = self._field(
            form, "模型 API 地址", "例如 http://127.0.0.1:8080 或 https://api.example.com/v1",
            "http://127.0.0.1:8080",
        )
        self.key = self._field(
            form, "API Key", "本地 llama-server 留空；远程服务填 Bearer key",
            "sk-...",
            password=True,
        )
        key_parent = self.key.parentWidget()
        key_layout = key_parent.layout()
        key_layout.removeWidget(self.key)
        key_row = QHBoxLayout()
        key_row.setContentsMargins(0, 0, 0, 0)
        key_row.setSpacing(6)
        key_row.addWidget(self.key, 1)
        self.eye = QPushButton("显示")
        self.eye.setObjectName("eye")
        self.eye.setCheckable(True)
        self.eye.setCursor(Qt.PointingHandCursor)
        self.eye.clicked.connect(self.toggle_key)
        key_row.addWidget(self.eye, 0)
        key_layout.insertLayout(0, key_row)

        self.model = self._field(
            form, "模型名", "远程 API 必填；本地 llama-server 可留空，自动读取别名",
            "例如 gpt-4o-mini / qwen-plus",
        )
        port_row = QHBoxLayout()
        port_label = QLabel("内部服务端口")
        port_label.setFixedWidth(96)
        self.port = QLineEdit("8765")
        self.port.setFixedWidth(104)
        self.port.setValidator(QIntValidator(1024, 65535, self))
        self.port.setPlaceholderText("8765")
        port_note = QLabel(
            "这是软件自己的 API 端口，不是模型端口；模型端口请改上面的“模型 API 地址”。"
            "保存后重启软件生效。"
        )
        port_note.setObjectName("tiny")
        port_note.setWordWrap(True)
        port_row.addWidget(port_label)
        port_row.addWidget(self.port, 0)
        port_row.addWidget(port_note, 1)
        form.addLayout(port_row)

        outer.addWidget(card)

        status_card = QFrame()
        status_card.setObjectName("softCard")
        sl = QHBoxLayout(status_card)
        sl.setContentsMargins(13, 9, 13, 9)
        self.dot = QLabel("●")
        self.dot.setStyleSheet(f"color: {MUTED}; font-size: 11px;")
        self.status = QLabel("尚未测试。保存后立即生效。")
        self.status.setObjectName("muted")
        self.status.setWordWrap(True)
        sl.addWidget(self.dot)
        sl.addWidget(self.status, 1)
        outer.addWidget(status_card)

        note = QLabel(
            "保存后，聊天、默写造句、译练批改都会使用新的 API；已经开始的请求不会中断。"
        )
        note.setObjectName("tiny")
        note.setWordWrap(True)
        outer.addWidget(note)

        actions = QHBoxLayout()
        reset = QPushButton("恢复本地默认")
        reset.setObjectName("ghost")
        reset.clicked.connect(self.reset_default)
        actions.addWidget(reset)
        actions.addStretch(1)
        self.test_btn = QPushButton("测试连接")
        self.test_btn.setObjectName("outline")
        self.test_btn.clicked.connect(self.test)
        actions.addWidget(self.test_btn)
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        self.save_btn = QPushButton("保存并关闭")
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self.save)
        actions.addWidget(self.save_btn)
        outer.addLayout(actions)

        self.load_config()

    def _field(self, form, label, hint, placeholder, password=False):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lab = QLabel(label)
        lab.setFixedWidth(96)
        lab.setStyleSheet(f"color: {INK}; font-weight: 600;")
        lay.addWidget(lab)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(3)
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        if password:
            edit.setEchoMode(QLineEdit.EchoMode.Password)
        hint_label = QLabel(hint)
        hint_label.setObjectName("tiny")
        hint_label.setWordWrap(True)
        rl.addWidget(edit)
        rl.addWidget(hint_label)
        lay.addWidget(right, 1)
        form.addWidget(row)
        return edit

    def toggle_key(self):
        if self.eye.isChecked():
            self.key.setEchoMode(QLineEdit.EchoMode.Normal)
            self.eye.setText("隐藏")
        else:
            self.key.setEchoMode(QLineEdit.EchoMode.Password)
            self.eye.setText("显示")

    def load_config(self):
        try:
            cfg = self.client.config()
            self.base.setText(cfg.get("llm_base", "http://127.0.0.1:8080"))
            self.key.setText(cfg.get("llm_api_key", ""))
            self.model.setText(cfg.get("llm_model", ""))
            self.port.setText(str(cfg.get("app_port", 8765)))
            self._original_port = int(cfg.get("app_port", 8765))
            self.status.setText("读取到当前配置。")
        except Exception as exc:
            self.status.setText(f"读取配置失败：{exc}")
            self.base.setText("http://127.0.0.1:8080")
            self._original_port = 8765

    def _port_value(self):
        text = self.port.text().strip()
        if not text:
            raise ValueError("内部服务端口不能为空")
        try:
            port = int(text)
        except ValueError:
            raise ValueError("内部服务端口必须是整数")
        if not (1024 <= port <= 65535):
            raise ValueError("内部服务端口必须在 1024–65535 之间")
        return port

    def payload(self):
        payload = {
            "llm_base": self.base.text().strip(),
            "llm_api_key": self.key.text().strip(),
            "llm_model": self.model.text().strip(),
        }
        try:
            payload["app_port"] = self._port_value()
        except ValueError:
            # 测试连接只需要模型地址；保存时再做严格校验并给出提示。
            pass
        return payload

    def reset_default(self):
        self.base.setText("http://127.0.0.1:8080")
        self.key.clear()
        self.model.clear()
        self.status.setText("已填入本地默认值，点“测试连接”或“保存并关闭”。")

    def set_busy(self, busy: bool):
        self.test_btn.setEnabled(not busy)
        self.save_btn.setEnabled(not busy)
        self.test_btn.setText("测试中…" if busy else "测试连接")
        self.save_btn.setText("保存中…" if busy else "保存并关闭")

    def test(self):
        if self.worker is not None:
            return
        payload = self.payload()
        if not payload["llm_base"].startswith(("http://", "https://")):
            self.status.setText("API 地址必须以 http:// 或 https:// 开头。")
            return
        self.set_busy(True)
        self.status.setText("正在连接模型 API……")
        self.worker = RequestWorker(lambda: self.client.test_config(payload), self)
        self.worker.ok.connect(self.test_ok)
        self.worker.failed.connect(self.test_failed)
        self.worker.start()

    def test_ok(self, result):
        self.worker = None
        self.set_busy(False)
        if result.get("ok"):
            self.dot.setStyleSheet(f"color: {TEAL}; font-size: 11px;")
            self.status.setText(f"连接成功 · {result.get('model') or '已连接'}")
        else:
            self.dot.setStyleSheet(f"color: {ORANGE}; font-size: 11px;")
            self.status.setText(result.get("detail") or "连接失败")

    def test_failed(self, message):
        self.worker = None
        self.set_busy(False)
        self.dot.setStyleSheet(f"color: {ORANGE}; font-size: 11px;")
        self.status.setText("测试失败：" + message)

    def save(self):
        if self.worker is not None:
            return
        payload = self.payload()
        if not payload["llm_base"].startswith(("http://", "https://")):
            self.status.setText("API 地址必须以 http:// 或 https:// 开头。")
            return
        try:
            self._port_value()
        except ValueError as exc:
            self.status.setText(str(exc))
            return
        self.set_busy(True)
        self.status.setText("正在保存配置……")
        self.worker = RequestWorker(lambda: self.client.save_config(payload), self)
        self.worker.ok.connect(self.save_ok)
        self.worker.failed.connect(self.save_failed)
        self.worker.start()

    def save_ok(self, result):
        self.worker = None
        self.set_busy(False)
        self.dot.setStyleSheet(f"color: {TEAL}; font-size: 11px;")
        port_changed = False
        try:
            port_changed = self._port_value() != getattr(self, "_original_port", 8765)
        except ValueError:
            pass
        if port_changed or result.get("restart_required"):
            self.status.setText("已保存。内部服务端口修改需要重启软件后生效。")
            QMessageBox.information(
                self,
                "端口已保存",
                f"内部服务端口已保存为 {self.port.text().strip()}。\n\n"
                "关闭软件再重新打开后生效；这不是模型端口，模型端口请改“模型 API 地址”。",
            )
            QTimer.singleShot(300, self.accept)
        else:
            self.status.setText("已保存，新的模型 API 已生效。")
            QTimer.singleShot(650, self.accept)
        self.saved.emit()

    def save_failed(self, message):
        self.worker = None
        self.set_busy(False)
        self.dot.setStyleSheet(f"color: {ORANGE}; font-size: 11px;")
        self.status.setText("保存失败：" + message)
