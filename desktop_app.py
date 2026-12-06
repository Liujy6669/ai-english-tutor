#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""刘老师 · AI 英语私教 —— 原生桌面版（PySide6，无 HTML 界面）。

启动时会自动复用本机 8765 上已运行的服务；若没有，则在后台启动同一个
FastAPI 服务（只作为内部 API 和外部调用接口，不打开浏览器），再显示 Qt 窗口。
"""
from __future__ import annotations

import html
import json
import os
import re
import socket
import sys
import threading
import time
import traceback
from datetime import date
from pathlib import Path

import httpx
import uvicorn
from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFrame, QGraphicsDropShadowEffect,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QScrollArea, QSizePolicy, QStackedWidget, QTextBrowser, QTextEdit,
    QToolButton, QVBoxLayout, QWidget,
)

BASE = Path(__file__).resolve().parent
APP_HOME = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else BASE
DATA_DIR = APP_HOME / "data"
LOG_DIR = APP_HOME / "logs"
for _d in (DATA_DIR, LOG_DIR):
    _d.mkdir(exist_ok=True)


def log(message: str):
    try:
        with open(LOG_DIR / "desktop.log", "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
    except Exception:
        pass


# ------------------------------------------------------------------ 视觉
BG = "#F6F2E9"
SIDEBAR = "#EFEBDF"
SURFACE = "#FFFDF8"
SURFACE_2 = "#FBF8F0"
INK = "#17251F"
MUTED = "#6E766E"
TEAL = "#0E5A49"
TEAL_DARK = "#0A4035"
TEAL_SOFT = "#E4F0E9"
ORANGE = "#C85B35"
ORANGE_SOFT = "#F8E9E1"
BORDER = "#E0DACB"
GREEN = "#2C7A5D"
RED = "#A9472B"

QSS = f"""
* {{
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
    outline: none;
}}
QWidget {{
    color: {INK};
    background: {BG};
    font-size: 13px;
}}
QLabel {{
    background: transparent;
}}
QMainWindow, QDialog {{
    background: {BG};
}}
QFrame#sidebar {{
    background: {SIDEBAR};
    border-right: 1px solid {BORDER};
}}
QFrame#topbar {{
    background: rgba(255, 253, 248, 210);
    border-bottom: 1px solid {BORDER};
}}
QFrame#card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame#softCard {{
    background: {SURFACE_2};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#heroCard {{
    background: {TEAL};
    border: none;
    border-radius: 14px;
}}
QFrame#composer {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 13px;
}}
QFrame#userBubble {{
    background: {TEAL};
    border: none;
    border-radius: 13px;
}}
QFrame#aiBubble {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 13px;
}}
QFrame#statTile {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 11px;
}}
QFrame#segmented {{
    background: #EDE8DB;
    border: 1px solid {BORDER};
    border-radius: 9px;
}}
QLabel#brandMark {{
    background: {TEAL};
    color: #F7F3E8;
    border-radius: 19px;
    font-size: 20px;
    font-weight: 600;
}}
QLabel#brandName {{
    font-size: 19px;
    font-weight: 700;
    color: {INK};
}}
QLabel#brandSub {{
    font-size: 10px;
    color: {MUTED};
}}
QLabel#eyebrow {{
    color: {TEAL};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.6px;
}}
QLabel#pageTitle {{
    font-family: "STZhongsong", "SimSun", "Microsoft YaHei UI";
    font-size: 27px;
    font-weight: 700;
    color: {INK};
}}
QLabel#pageSub {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#sectionTitle {{
    font-family: "STZhongsong", "SimSun", "Microsoft YaHei UI";
    font-size: 20px;
    font-weight: 700;
}}
QLabel#muted {{
    color: {MUTED};
}}
QLabel#tiny {{
    color: {MUTED};
    font-size: 10px;
}}
QLabel#heroKicker {{
    color: #B8D9CB;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#heroDays {{
    color: #FFF9EA;
    font-family: "STZhongsong", "SimSun";
    font-size: 30px;
    font-weight: 700;
}}
QLabel#heroText {{
    color: #E6F1EA;
    font-size: 10px;
}}
QLabel#questionZh {{
    font-family: "STZhongsong", "SimSun", "Microsoft YaHei UI";
    font-size: 22px;
    font-weight: 700;
    color: {INK};
}}
QLabel#wordPrompt {{
    font-family: "Georgia", "STZhongsong", serif;
    font-size: 30px;
    font-weight: 700;
    color: {TEAL_DARK};
}}
QLabel#scoreBig {{
    font-family: "Georgia", "STZhongsong", serif;
    font-size: 38px;
    font-weight: 700;
    color: {GREEN};
}}
QLabel#feedbackGood {{
    color: {GREEN};
    font-weight: 700;
}}
QLabel#feedbackBad {{
    color: {RED};
    font-weight: 700;
}}
QLabel#chip {{
    background: {TEAL_SOFT};
    color: {TEAL};
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 10px;
    font-weight: 600;
}}
QLabel#chipOrange {{
    background: {ORANGE_SOFT};
    color: {ORANGE};
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 10px;
    font-weight: 600;
}}
QLabel#chipGrey {{
    background: #F0ECE2;
    color: {MUTED};
    border-radius: 10px;
    padding: 3px 9px;
    font-size: 10px;
}}
QLabel#statusPill {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 13px;
    padding: 5px 10px;
    color: {MUTED};
    font-size: 11px;
}}
QLabel#sourceText {{
    color: {MUTED};
    font-size: 10px;
}}
QPushButton {{
    border: none;
    background: transparent;
    padding: 7px 10px;
    border-radius: 8px;
}}
QPushButton:hover {{
    background: #EAE4D7;
}}
QPushButton#primary {{
    background: {TEAL};
    color: #FFFDF8;
    font-weight: 700;
    padding: 9px 18px;
    border-radius: 9px;
}}
QPushButton#primary:hover {{
    background: {TEAL_DARK};
}}
QPushButton#primary:disabled {{
    background: #A8BDB4;
    color: #F2F5F2;
}}
QPushButton#outline {{
    background: transparent;
    border: 1px solid {BORDER};
    color: {INK};
    padding: 8px 14px;
    border-radius: 9px;
}}
QPushButton#outline:hover {{
    border-color: #B9B19F;
    background: #F2EEE4;
}}
QPushButton#ghost {{
    color: {MUTED};
    padding: 7px 10px;
}}
QPushButton#ghost:hover {{
    color: {INK};
    background: #EDE8DC;
}}
QPushButton#orange {{
    color: {ORANGE};
    border: 1px solid #E8B8A4;
    background: {ORANGE_SOFT};
    padding: 7px 12px;
    border-radius: 9px;
    font-weight: 600;
}}
QPushButton#chipBtn {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    color: {MUTED};
    padding: 5px 10px;
    border-radius: 9px;
    font-size: 11px;
}}
QPushButton#chipBtn:hover {{
    color: {TEAL};
    border-color: #A9C8BA;
    background: {TEAL_SOFT};
}}
QPushButton#seg {{
    background: transparent;
    color: {MUTED};
    padding: 5px 11px;
    border-radius: 7px;
    font-size: 11px;
}}
QPushButton#seg:checked {{
    background: {SURFACE};
    color: {TEAL};
    font-weight: 700;
    border: 1px solid {BORDER};
}}
QPushButton#option {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    color: {INK};
    text-align: left;
    padding: 10px 13px;
    border-radius: 9px;
}}
QPushButton#option:hover {{
    border-color: #A9C8BA;
    background: #F6FBF8;
}}
QPushButton#optionCorrect {{
    background: {TEAL_SOFT};
    border: 1px solid #73A990;
    color: {TEAL};
    text-align: left;
    padding: 10px 13px;
    border-radius: 9px;
    font-weight: 700;
}}
QPushButton#optionWrong {{
    background: {ORANGE_SOFT};
    border: 1px solid #D89A82;
    color: {RED};
    text-align: left;
    padding: 10px 13px;
    border-radius: 9px;
}}
QPushButton#optionDim {{
    background: #F5F1E8;
    border: 1px solid #E7E1D5;
    color: #8D938B;
    text-align: left;
    padding: 10px 13px;
    border-radius: 9px;
}}
QPushButton#nav {{
    background: transparent;
    color: #33443B;
    text-align: left;
    padding: 4px 8px;
    border-radius: 9px;
    font-size: 12px;
}}
QPushButton#nav:hover {{
    background: #E6E0D2;
}}
QPushButton#nav:checked {{
    background: {TEAL_SOFT};
    color: {TEAL};
    font-weight: 700;
}}
QLineEdit, QTextEdit {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 8px 10px;
    color: {INK};
    selection-background-color: #B9D9C9;
}}
QLineEdit:focus, QTextEdit:focus {{
    border-color: #78A891;
}}
QTextBrowser {{
    background: transparent;
    border: none;
    color: {INK};
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #CFC8B8;
    border-radius: 4px;
    min-height: 26px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QToolButton#nav {{
    background: transparent;
    color: #33443B;
    text-align: left;
    padding: 4px 8px;
    border-radius: 9px;
    font-size: 12px;
}}
QToolButton#nav:hover {{
    background: #E6E0D2;
}}
QToolButton#nav:checked {{
    background: {TEAL_SOFT};
    color: {TEAL};
    font-weight: 700;
}}
QToolButton#sourceBtn {{
    color: {MUTED};
    font-size: 10px;
    border: none;
    padding: 2px 0;
}}
QToolButton#sourceBtn:hover {{
    color: {TEAL};
}}
QToolButton#eye {{
    border: 1px solid {BORDER};
    background: {SURFACE};
    border-radius: 7px;
    padding: 4px 8px;
    color: {MUTED};
    font-size: 10px;
}}
QPushButton#eye {{
    border: 1px solid {BORDER};
    background: {SURFACE};
    border-radius: 7px;
    padding: 7px 10px;
    color: {MUTED};
    font-size: 10px;
}}
QPushButton#eye:hover {{
    color: {TEAL};
    border-color: #A9C8BA;
}}
QFrame#coursePanel {{
    background: {SURFACE_2};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QFrame#progressCard {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QLabel#courseStage {{
    color: {MUTED};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    padding: 7px 3px 2px 3px;
}}
QPushButton#courseItem {{
    background: transparent;
    color: #33443B;
    text-align: left;
    padding: 6px 8px;
    border-radius: 8px;
    font-size: 11px;
}}
QPushButton#courseItem:hover {{
    background: #EAE4D7;
}}
QPushButton#courseItem:checked {{
    background: {TEAL_SOFT};
    color: {TEAL};
    font-weight: 700;
}}
QFrame#lessonHeader {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}
QLabel#lessonKicker {{
    color: {TEAL};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.4px;
}}
QLabel#lessonChip {{
    background: {TEAL_SOFT};
    color: {TEAL};
    border-radius: 9px;
    padding: 2px 8px;
    font-size: 10px;
    font-weight: 600;
}}
QLabel#lessonTitle {{
    font-family: "STZhongsong", "SimSun", "Microsoft YaHei UI";
    font-size: 23px;
    font-weight: 700;
    color: {INK};
}}
QLabel#lessonGoal {{
    color: {MUTED};
    font-size: 12px;
}}
QLabel#bodyText {{
    color: {INK};
    font-size: 12.5px;
}}
QLabel#lessonH {{
    color: {TEAL_DARK};
    font-size: 16px;
    font-weight: 700;
}}
QFrame#ruleCard {{
    background: {TEAL_SOFT};
    border: 1px solid #C9DED3;
    border-radius: 11px;
}}
QLabel#ruleText {{
    color: {TEAL_DARK};
    font-size: 12px;
}}
QFrame#exampleCard {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-left: 3px solid {ORANGE};
    border-radius: 10px;
}}
QLabel#exampleEn {{
    color: {TEAL_DARK};
    font-family: "Georgia", "STZhongsong", serif;
    font-size: 13px;
    font-weight: 700;
}}
QLabel#exampleZh {{
    color: {MUTED};
    font-size: 11.5px;
}}
QLabel#exampleNote {{
    color: {ORANGE};
    font-size: 10.5px;
}}
QFrame#tipCard {{
    background: {ORANGE_SOFT};
    border: 1px solid #E8C4B2;
    border-radius: 10px;
}}
QLabel#tipText {{
    color: #7A402C;
    font-size: 11.5px;
}}
QFrame#tableCard {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 11px;
}}
QLabel#tableHead {{
    color: {TEAL};
    font-size: 10.5px;
    font-weight: 700;
}}
QLabel#tableCell {{
    color: {INK};
    font-size: 11.5px;
}}
QFrame#quizCard {{
    background: {SURFACE_2};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QLabel#askKicker {{
    color: {ORANGE};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#askQuestion {{
    color: {INK};
    font-size: 12.5px;
    font-weight: 700;
}}
QFrame#askCard {{
    background: #FBF6EA;
    border: 1px solid #E3D4B9;
    border-radius: 12px;
}}
QPushButton#askOption {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    color: {INK};
    text-align: left;
    padding: 8px 10px;
    border-radius: 8px;
    font-size: 11.5px;
}}
QPushButton#askOption:hover {{
    border-color: #A9C8BA;
    background: #F6FBF8;
}}
QFrame#specialCard {{
    background: #F4EFE2;
    border: 1px solid #D9CDB6;
    border-radius: 10px;
}}
QLabel#specialTitle {{
    color: {ORANGE};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#specialItem {{
    color: #4B4233;
    font-size: 11.5px;
}}
QFrame#lessonNav {{
    background: transparent;
}}
QPushButton#doneBtn {{
    background: {TEAL_SOFT};
    color: {TEAL};
    border: 1px solid #B7D5C7;
    padding: 8px 14px;
    border-radius: 9px;
    font-weight: 700;
}}
QProgressBar {{
    background: #E9E2D5;
    border: none;
    border-radius: 3px;
}}
QProgressBar::chunk {{
    background: {TEAL};
    border-radius: 3px;
}}
QMessageBox {{
    background: {SURFACE};
}}
"""


def apply_theme(app: QApplication):
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    font = QFont("Microsoft YaHei UI")
    font.setPointSize(9)
    app.setFont(font)


# ------------------------------------------------------------------ 基础工具
def today() -> str:
    return date.today().isoformat()


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def hline():
    line = QFrame()
    line.setFrameShape(QFrame.HLine)
    line.setStyleSheet(f"color: {BORDER}; background: {BORDER}; max-height: 1px;")
    return line


def make_nav_icon(char: str, color: str = TEAL, bg: str = TEAL_SOFT) -> QIcon:
    pix = QPixmap(30, 30)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(bg))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(0, 0, 30, 30, 8, 8)
    p.setPen(QColor(color))
    f = QFont("Microsoft YaHei UI")
    f.setPointSize(9)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pix.rect(), Qt.AlignCenter, char)
    p.end()
    return QIcon(pix)


def make_chip(text: str, style: str = "chip") -> QLabel:
    label = QLabel(text)
    label.setObjectName(style)
    label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return label


def add_shadow(widget: QWidget, blur=26, y=5, alpha=28):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, y)
    effect.setColor(QColor(35, 42, 35, alpha))
    widget.setGraphicsEffect(effect)


PRIMARY_BUTTON_STYLE = f"""
QPushButton {{
    background: {TEAL};
    color: #FFFDF8;
    border: none;
    border-radius: 9px;
    padding: 9px 18px;
    font-weight: 700;
}}
QPushButton:hover {{
    background: {TEAL_DARK};
}}
QPushButton:disabled {{
    background: #A8BDB4;
    color: #F2F5F2;
}}
"""


def style_primary(button: QPushButton):
    button.setObjectName("primary")
    button.setStyleSheet(PRIMARY_BUTTON_STYLE)
    button.setCursor(Qt.PointingHandCursor)
    return button


class Card(QFrame):
    def __init__(self, soft=False, parent=None):
        super().__init__(parent)
        self.setObjectName("softCard" if soft else "card")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)


class StatTile(QFrame):
    def __init__(self, caption: str, value: str = "—", parent=None):
        super().__init__(parent)
        self.setObjectName("statTile")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumWidth(104)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 9, 14, 9)
        lay.setSpacing(1)
        self.value = QLabel(value)
        self.value.setAlignment(Qt.AlignCenter)
        self.value.setStyleSheet(f"font-size: 20px; font-weight: 700; color: {TEAL};")
        self.caption = QLabel(caption)
        self.caption.setAlignment(Qt.AlignCenter)
        self.caption.setObjectName("tiny")
        lay.addWidget(self.value)
        lay.addWidget(self.caption)

    def set_value(self, value):
        self.value.setText(str(value))


class PageHeading(QWidget):
    def __init__(self, eyebrow: str, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(3)
        e = QLabel(eyebrow)
        e.setObjectName("eyebrow")
        t = QLabel(title)
        t.setObjectName("pageTitle")
        s = QLabel(subtitle)
        s.setObjectName("pageSub")
        s.setWordWrap(True)
        lay.addWidget(e)
        lay.addWidget(t)
        lay.addWidget(s)


class EmptyState(QWidget):
    def __init__(self, mark: str, title: str, subtitle: str, button_text: str | None = None, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(30, 46, 30, 46)
        lay.setSpacing(8)
        mark_label = QLabel(mark)
        mark_label.setAlignment(Qt.AlignCenter)
        mark_label.setFixedSize(54, 54)
        mark_label.setStyleSheet(
            f"background: {TEAL_SOFT}; color: {TEAL}; border-radius: 27px; "
            "font-size: 22px; font-weight: 700;"
        )
        title_label = QLabel(title)
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet(f"font-family: 'STZhongsong','SimSun'; font-size: 21px; font-weight: 700; color: {INK};")
        sub_label = QLabel(subtitle)
        sub_label.setAlignment(Qt.AlignCenter)
        sub_label.setWordWrap(True)
        sub_label.setObjectName("muted")
        lay.addWidget(mark_label, 0, Qt.AlignHCenter)
        lay.addWidget(title_label)
        lay.addWidget(sub_label)
        self.button = None
        if button_text:
            self.button = QPushButton(button_text)
            self.button.setObjectName("primary")
            self.button.setCursor(Qt.PointingHandCursor)
            lay.addWidget(self.button, 0, Qt.AlignHCenter)
        lay.addStretch()


class Segmented(QWidget):
    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.group = QButtonGroup(self)
        self.buttons = []
        frame = QFrame()
        frame.setObjectName("segmented")
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        for i, (label, value) in enumerate(items):
            b = QPushButton(label)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setProperty("value", value)
            if i == 0:
                b.setChecked(True)
            self.group.addButton(b, i)
            self.buttons.append(b)
            lay.addWidget(b)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        outer.addStretch()

    def value(self):
        b = self.group.checkedButton()
        return b.property("value") if b else None

    def set_value(self, value):
        for b in self.buttons:
            if b.property("value") == value:
                b.setChecked(True)
                return


# ------------------------------------------------------------------ 后端/API
class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, base: str):
        self.base = base.rstrip("/")

    def request(self, method: str, path: str, timeout=30, **kwargs):
        try:
            with httpx.Client(timeout=timeout) as client:
                r = client.request(method, self.base + path, **kwargs)
        except Exception as exc:
            raise ApiError(f"连不上内部服务：{exc}") from exc
        if r.status_code >= 400:
            detail = r.text[:500]
            try:
                data = r.json()
                detail = data.get("error") or data.get("detail") or detail
            except Exception:
                pass
            raise ApiError(f"HTTP {r.status_code}：{detail}")
        try:
            return r.json()
        except Exception as exc:
            raise ApiError(f"返回不是 JSON：{r.text[:200]}") from exc

    def get(self, path: str, params=None, timeout=30):
        return self.request("GET", path, params=params, timeout=timeout)

    def post(self, path: str, payload=None, timeout=180):
        return self.request("POST", path, json=payload, timeout=timeout)

    def health(self):
        return self.get("/api/health", timeout=3)

    def config(self):
        return self.get("/api/config", timeout=5)

    def save_config(self, payload):
        return self.post("/api/config", payload, timeout=10)

    def test_config(self, payload):
        return self.post("/api/config/test", payload, timeout=15)


class Backend:
    """复用已运行的服务；没有就启动一个隐藏的内部服务。"""

    def __init__(self):
        # 先按用户配置的端口初始化，主窗口创建时就用这个地址，避免窗口先按 8765
        # 发请求、后台却实际起在其他端口。这里直接读 config.json，避免启动时导入重型 server 模块。
        try:
            cfg = json.loads((APP_HOME / "config.json").read_text("utf-8"))
            self.port = int(os.environ.get("APP_PORT", cfg.get("app_port", 8765)))
        except Exception:
            self.port = 8765
        self.server = None
        self.thread = None
        self.external = False
        self.error = ""
        self.done = False

    def _healthy(self, base):
        try:
            # /api/ping 不访问模型，模型没启动或加载很慢时也能快速判断内部服务是否就绪。
            r = httpx.get(base + "/api/ping", timeout=1.2)
            data = r.json()
            return r.status_code == 200 and "kb" in data and data.get("teacher") == "刘老师"
        except Exception:
            return False

    def _can_bind(self, port):
        """准确判断端口能不能由本进程绑定；不要用 SO_REUSEADDR，否则会误判。"""
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(("127.0.0.1", int(port)))
            return True
        except OSError:
            return False
        finally:
            try:
                s.close()
            except Exception:
                pass

    def _stop_server(self):
        if self.server is not None:
            try:
                self.server.should_exit = True
            except Exception:
                pass
        if self.thread is not None and self.thread.is_alive():
            try:
                self.thread.join(timeout=1.2)
            except Exception:
                pass
        self.server = None
        self.thread = None

    def _wait_ready(self, base, seconds=10):
        deadline = time.time() + seconds
        while time.time() < deadline:
            if self._healthy(base):
                return True
            if self.thread is not None and not self.thread.is_alive():
                return False
            time.sleep(0.2)
        return False

    def _serve(self):
        try:
            self.server.run()
        except Exception:
            log("[BACKEND] uvicorn 异常：\n" + traceback.format_exc())

    def start(self):
        self.done = False
        try:
            import server
            base_port = int(server.APP_PORT)
        except Exception:
            base_port = 8765

        # 1) 优先复用已经健康运行的服务
        base = f"http://127.0.0.1:{base_port}"
        if self._healthy(base):
            self.port = base_port
            self.external = True
            self.done = True
            log(f"[BACKEND] 复用已运行服务：{base}")
            return True

        # 2) 端口被占用/上一次服务没退干净时，自动换下一个端口。
        #    这样不会因为 8765 的 TIME_WAIT 或残留进程而整个窗口都打不开。
        candidates = [base_port] + [base_port + i for i in range(1, 5)]
        errors = []
        for port in candidates:
            if not self._can_bind(port):
                errors.append(f"{port} 被占用")
                log(f"[BACKEND] 端口 {port} 被占用，尝试下一个")
                continue
            base = f"http://127.0.0.1:{port}"
            try:
                import server
                config = uvicorn.Config(
                    server.app, host="127.0.0.1", port=port,
                    log_level="warning", access_log=False, log_config=None,
                )
                self.server = uvicorn.Server(config)
                self.thread = threading.Thread(target=self._serve, daemon=True, name="tutor-api")
                self.thread.start()
                log(f"[BACKEND] 正在启动内部服务：{base}")
                if self._wait_ready(base, seconds=10):
                    self.port = port
                    self.external = False
                    self.done = True
                    log(f"[BACKEND] 内部服务就绪：{base}")
                    return True
                errors.append(f"{port} 启动超时")
            except Exception as exc:
                errors.append(f"{port} 启动异常：{exc}")
                log(f"[BACKEND] {port} 启动异常：{exc}")
            self._stop_server()

        self.error = "内部服务没有起来：" + "；".join(errors) + "。请关闭其他“AI英语私教”进程后重试。"
        self.done = True
        log("[BACKEND] " + self.error)
        return False

    def stop(self):
        if self.server is not None:
            try:
                self.server.should_exit = True
                if self.thread:
                    self.thread.join(timeout=3)
            except Exception:
                pass


class Store:
    def __init__(self):
        self.path = DATA_DIR / "desktop_state.json"
        self.data = {}
        try:
            if self.path.exists():
                self.data = json.loads(self.path.read_text("utf-8"))
        except Exception:
            self.data = {}

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value

    def save(self):
        try:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), "utf-8")
        except Exception as exc:
            log(f"保存状态失败：{exc}")

    def stats(self, key):
        data = self.get(key, {})
        if not isinstance(data, dict) or data.get("date") != today():
            data = {"date": today(), "total": 0, "correct": 0, "streak": 0, "best": 0,
                    "score_sum": 0.0, "best_score": 0.0}
            self.set(key, data)
        for k in ("total", "correct", "streak", "best"):
            data[k] = int(data.get(k, 0) or 0)
        data["score_sum"] = float(data.get("score_sum", 0) or 0)
        data["best_score"] = float(data.get("best_score", 0) or 0)
        return data


class RequestWorker(QThread):
    ok = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        log("RequestWorker start")
        try:
            result = self.fn()
            log("RequestWorker result")
            if not self._stop:
                self.ok.emit(result)
        except Exception as exc:
            log(f"RequestWorker error: {exc}")
            if not self._stop:
                self.failed.emit(str(exc))
        log("RequestWorker end")


class ChatWorker(QThread):
    sources = Signal(list)
    delta = Signal(str)
    done = Signal(dict)
    failed = Signal(str)

    def __init__(self, base: str, payload: dict, parent=None):
        super().__init__(parent)
        self.base = base.rstrip("/")
        self.payload = payload
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            with httpx.Client(timeout=None) as client:
                with client.stream(
                    "POST", self.base + "/api/chat", json=self.payload,
                    headers={"Content-Type": "application/json"},
                ) as r:
                    if r.status_code != 200:
                        body = r.read().decode("utf-8", "ignore")[:500]
                        self.failed.emit(f"HTTP {r.status_code}：{body}")
                        return
                    for line in r.iter_lines():
                        if self._stop:
                            return
                        if not line or not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if not data:
                            continue
                        try:
                            ev = json.loads(data)
                        except Exception:
                            continue
                        typ = ev.get("type")
                        if typ == "sources":
                            self.sources.emit(ev.get("sources") or [])
                        elif typ == "delta":
                            self.delta.emit(ev.get("text") or "")
                        elif typ == "done":
                            self.done.emit(ev)
                        elif typ == "error":
                            self.failed.emit(ev.get("message") or "模型出错")
                            return
        except Exception as exc:
            if not self._stop:
                self.failed.emit(f"连接中断：{exc}")


# ------------------------------------------------------------------ 聊天气泡
class MessageBubble(QFrame):
    def __init__(self, role: str, text: str = "", parent=None):
        super().__init__(parent)
        self.role = role
        self.setObjectName("userBubble" if role == "user" else "aiBubble")
        self.setAttribute(Qt.WA_StyledBackground, True)
        if role == "user":
            self.setStyleSheet(
                f"QFrame#userBubble {{ background: {TEAL}; border: none; border-radius: 13px; }}"
            )
        else:
            self.setStyleSheet(
                f"QFrame#aiBubble {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 13px; }}"
            )
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(15, 11, 15, 10)
        lay.setSpacing(5)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        self.role_label = QLabel("你" if role == "user" else "刘老师")
        self.role_label.setStyleSheet(
            "color: #D9EFE5; font-size: 10px; font-weight: 700;" if role == "user"
            else f"color: {TEAL}; font-size: 10px; font-weight: 700;"
        )
        head.addWidget(self.role_label)
        head.addStretch()
        self.meta = QLabel("")
        self.meta.setStyleSheet("color: #BBD9CB; font-size: 9px;" if role == "user" else f"color: {MUTED}; font-size: 9px;")
        head.addWidget(self.meta)
        lay.addLayout(head)

        self.body = QTextBrowser()
        self.body.setOpenExternalLinks(True)
        self.body.setReadOnly(True)
        self.body.setFrameShape(QFrame.NoFrame)
        self.body.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body.setStyleSheet("QTextBrowser { background: transparent; border: none; }")
        self.body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        if role == "user":
            self.body.setPlainText(text)
            self.body.setStyleSheet("QTextBrowser { background: transparent; border: none; color: #FFFDF8; }")
        else:
            self.set_markdown(text)
        lay.addWidget(self.body)

        self.source_btn = QToolButton()
        self.source_btn.setObjectName("sourceBtn")
        self.source_btn.setCursor(Qt.PointingHandCursor)
        self.source_btn.hide()
        self.source_btn.clicked.connect(self.show_sources)
        lay.addWidget(self.source_btn, 0, Qt.AlignLeft)
        self._sources = []
        QTimer.singleShot(0, self.adjust_height)

    def set_markdown(self, text: str):
        self.body.setMarkdown(text or " ")
        QTimer.singleShot(0, self.adjust_height)

    def set_plain(self, text: str):
        self.body.setPlainText(text or " ")
        QTimer.singleShot(0, self.adjust_height)

    def append_markdown(self, text: str):
        self.body.setMarkdown(text or " ")
        self.adjust_height()

    def adjust_height(self):
        try:
            width = max(220, self.body.viewport().width())
            self.body.document().setTextWidth(width)
            h = int(self.body.document().size().height()) + 6
            self.body.setFixedHeight(min(max(h, 24), 620))
        except Exception:
            pass

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self.adjust_height)

    def set_sources(self, sources):
        self._sources = sources or []
        if self._sources:
            self.source_btn.setText(f"依据 {len(self._sources)} 段资料  ›")
            self.source_btn.show()
        else:
            self.source_btn.hide()

    def show_sources(self):
        if not self._sources:
            return
        lines = []
        for s in self._sources[:8]:
            name = s.get("source") or "资料"
            page = s.get("page")
            heading = s.get("heading") or ""
            suffix = f" · p.{page}" if page else ""
            if heading:
                suffix += f" · {heading}"
            lines.append(f"• {name}{suffix}")
        QMessageBox.information(self, "这轮依据的资料", "\n".join(lines))


class MessageRow(QWidget):
    def __init__(self, role: str, text: str, parent=None):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.bubble = MessageBubble(role, text)
        if role == "user":
            row.addStretch(1)
            row.addWidget(self.bubble, 0)
        else:
            row.addWidget(self.bubble, 1)
