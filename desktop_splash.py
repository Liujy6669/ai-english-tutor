# -*- coding: utf-8 -*-
"""启动动画：在主窗口出现前显示，纯 Qt 绘制，不依赖图片资源。"""
from __future__ import annotations

import math

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QApplication, QWidget


class StartSplash(QWidget):
    """深墨绿底 + 印章 + 流动讲义的启动画面。"""

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(480, 300)
        self.phase = 0.0
        self.closing = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(33)

        self._center()
        self.setWindowOpacity(0.0)
        self.fade_in = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade_in.setDuration(280)
        self.fade_in.setStartValue(0.0)
        self.fade_in.setEndValue(1.0)
        self.fade_in.setEasingCurve(QEasingCurve.OutCubic)
        self.fade_in.start()

    def _center(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        self.move(
            avail.x() + (avail.width() - self.width()) // 2,
            avail.y() + (avail.height() - self.height()) // 2,
        )

    def tick(self):
        if not self.closing:
            self.phase = (self.phase + 0.018) % 1.0
            self.update()

    def finish(self):
        if self.closing:
            return
        self.closing = True
        self.timer.stop()
        self.fade_out = QPropertyAnimation(self, b"windowOpacity", self)
        self.fade_out.setDuration(180)
        self.fade_out.setStartValue(self.windowOpacity())
        self.fade_out.setEndValue(0.0)
        self.fade_out.setEasingCurve(QEasingCurve.InCubic)
        self.fade_out.finished.connect(self.close)
        self.fade_out.start()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        card = QRectF(12, 12, w - 24, h - 24)

        # 深墨绿卡片与右上角的柔和光晕
        bg = QLinearGradient(card.topLeft(), card.bottomRight())
        bg.setColorAt(0.0, QColor("#0A352B"))
        bg.setColorAt(0.55, QColor("#0E4A3B"))
        bg.setColorAt(1.0, QColor("#082A23"))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(bg))
        p.drawRoundedRect(card, 22, 22)

        glow = QRadialGradient(w * 0.78, h * 0.18, 150)
        glow.setColorAt(0.0, QColor(217, 179, 108, 42))
        glow.setColorAt(1.0, QColor(217, 179, 108, 0))
        p.setBrush(QBrush(glow))
        p.drawEllipse(QRectF(w * 0.48, -80, 300, 300))

        # 细网格/讲义线
        p.setPen(QPen(QColor(240, 231, 210, 18), 1))
        for i in range(1, 6):
            x = card.left() + 28 + i * 76
            p.drawLine(int(x), int(card.top() + 28), int(x), int(card.bottom() - 28))

        # 左侧印章：外圈缓慢旋转 + 内圈“刘”
        seal = QRectF(42, 82, 104, 104)
        p.setBrush(QColor("#F0E7D2"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(seal)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#D9B36C"), 2))
        span = 250 * 16
        start = int((-self.phase * 360) * 16)
        p.drawArc(seal.adjusted(-8, -8, 8, 8), start, span)

        p.setPen(QColor("#0E4A3B"))
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(46)
        f.setBold(True)
        p.setFont(f)
        p.drawText(seal, Qt.AlignCenter, "刘")

        # 标题区
        p.setPen(QColor("#F6F2E9"))
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(30)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(178, 72, 260, 42), Qt.AlignLeft | Qt.AlignVCenter, "刘老师")

        p.setPen(QColor("#D9B36C"))
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(14)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(180, 116, 240, 24), Qt.AlignLeft | Qt.AlignVCenter, "AI 英语私教")

        p.setPen(QColor(246, 242, 233, 150))
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(QRectF(180, 143, 260, 22), Qt.AlignLeft | Qt.AlignVCenter, "上海高考 · 语法 / 词汇 / 翻译")

        # 标题下方流动的金色划线
        line_y = 180
        p.setPen(QPen(QColor(240, 231, 210, 38), 1))
        p.drawLine(180, line_y, 392, line_y)
        sweep_w = 70
        sweep_x = 180 + (392 - 180 - sweep_w) * self.phase
        grad = QLinearGradient(sweep_x, 0, sweep_x + sweep_w, 0)
        grad.setColorAt(0.0, QColor(217, 179, 108, 0))
        grad.setColorAt(0.5, QColor(217, 179, 108, 220))
        grad.setColorAt(1.0, QColor(217, 179, 108, 0))
        p.setPen(QPen(QBrush(grad), 2))
        p.drawLine(int(sweep_x), line_y, int(sweep_x + sweep_w), line_y)

        # 底部进度轨与呼吸点
        track = QRectF(44, 246, w - 88, 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(246, 242, 233, 32))
        p.drawRoundedRect(track, 1, 1)
        p.setBrush(QColor("#D9B36C"))
        p.drawRoundedRect(QRectF(track.left(), track.top(), track.width() * (0.22 + 0.55 * self.phase), 2), 1, 1)

        p.setPen(QColor(246, 242, 233, 150))
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(10)
        p.setFont(f)
        p.drawText(QRectF(44, 258, 250, 20), Qt.AlignLeft | Qt.AlignVCenter, "正在整理今天的讲义")

        for i in range(3):
            alpha = 70 + int(120 * (0.5 + 0.5 * math.sin(self.phase * math.pi * 2 - i * 0.8)))
            p.setBrush(QColor(217, 179, 108, alpha))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(398 + i * 13, 264, 5, 5))

        p.end()
