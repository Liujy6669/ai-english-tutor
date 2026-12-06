# -*- coding: utf-8 -*-
"""原生主窗口：侧栏分区、顶部状态、设置面板、各板块页面。"""
from __future__ import annotations

import sys
import threading
import traceback
from datetime import date
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QPushButton, QSizePolicy, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget,
)

from desktop_app import (
    BORDER, BG, INK, MUTED, ORANGE, SIDEBAR, SURFACE, TEAL, ApiClient, Backend,
    PageHeading, RequestWorker, Store, apply_theme, log, make_nav_icon,
)
from desktop_chat import ChatPage
from desktop_grammar_course import GrammarCoursePage
from desktop_practice import DictationPage, RarePage, TranslationPage, WordLabPage
from desktop_settings import SettingsDialog
from desktop_splash import StartSplash


BOARDS = [
    {
        "key": "grammar", "nav": "语法", "icon": "法",
        "eyebrow": "CHAT · 语法", "title": "语法，先看句子骨架",
        "subtitle": "虚拟语气、非谓语、从句、时态语态；先判结构，再选答案。",
        "board": "grammar", "mode": "teach",
        "prompts": ["虚拟语气怎么判断？", "非谓语动词做题顺序", "给我 5 道语法填空"],
        "empty_title": "把句子骨架拆开看",
        "empty_sub": "可以发一道题、一个句子，或直接问某个语法点。",
        "placeholder": "例如：这道虚拟语气为什么选 had done？",
    },
    {
        "key": "grammar_course", "nav": "系统", "icon": "系",
        "eyebrow": "SYSTEM · 系统语法", "title": "从 0 开始，搭一套语法骨架",
        "subtitle": "39 节从零开始的系统课，9 个模块：词性、成分、动词、从句、非谓语、虚拟语气、倒装、省略和语法填空。",
    },
    {
        "key": "vocab", "nav": "词汇", "icon": "词",
        "eyebrow": "CHAT · 词汇", "title": "词汇，背搭配而不是背孤词",
        "subtitle": "十一选十、词块搭配、易混词、熟词僻义。",
        "board": "vocab", "mode": "vocab",
        "prompts": ["十一选十先判词性", "abandon 的高频搭配", "熟词僻义怎么背"],
        "empty_title": "从一个词块开始",
        "empty_sub": "发一个词、一组易混词，或直接贴十一选十题目。",
        "placeholder": "例如：affect 和 effect 怎么区分？",
    },
    {
        "key": "wordlab", "nav": "抽词", "icon": "抽",
        "eyebrow": "WORD LAB · 抽词", "title": "抽一个，答一个",
        "subtitle": "单词和词组分开抽；英→中四选一，中→英直接拼写。",
    },
    {
        "key": "dictation", "nav": "默写", "icon": "写",
        "eyebrow": "DICTATION · 默写", "title": "看中文，把例句填完整",
        "subtitle": "模型从词库选词，现场造一个上海高考难度的例句；你填回被挖掉的词。",
    },
    {
        "key": "rare", "nav": "僻义", "icon": "僻",
        "eyebrow": "RARE SENSE · 熟词僻义", "title": "认识它，更要认识它的另一半",
        "subtitle": "471 条熟词僻义，全部可抽查；435 条有干净原文例句，可做默写。",
    },
    {
        "key": "reading", "nav": "阅读", "icon": "读",
        "eyebrow": "CHAT · 阅读", "title": "阅读，先定位再判断",
        "subtitle": "C 篇定位、长难句拆主干、完形上下文、七选五衔接。",
        "board": "reading", "mode": "teach",
        "prompts": ["C 篇怎么定位？", "长难句拆主干", "七选五衔接词"],
        "empty_title": "把证据句找出来",
        "empty_sub": "贴文章、题目或一个长难句，刘老师先带你定位证据。",
        "placeholder": "例如：这篇 C 篇第 3 题为什么选 B？",
    },
    {
        "key": "translate", "nav": "翻译", "icon": "译",
        "eyebrow": "CHAT · 翻译", "title": "翻译，先拆得分点",
        "subtitle": "四字格、句型、词块、语序；先判断哪里是得分点。",
        "board": "translate", "mode": "translate",
        "prompts": ["四字格翻译技巧", "这句怎么翻：日积月累", "翻译得分点怎么拆"],
        "empty_title": "一句中文，拆成几个得分点",
        "empty_sub": "把中文原句发来，刘老师先拆得分点，再给参考译文。",
        "placeholder": "例如：面对挑战，这家老店多措并举，转危为机。",
    },
    {
        "key": "translab", "nav": "译练", "icon": "译",
        "eyebrow": "TRANSLATION LAB · 译练", "title": "先自己译，再让老师改",
        "subtitle": "程序出中文，你写英文；提交后老师按得分点修改、打分，并给出参考译文。",
    },
    {
        "key": "writing", "nav": "作文", "icon": "文",
        "eyebrow": "CHAT · 作文", "title": "作文，先搭段落功能",
        "subtitle": "指导性写作 25 分制、段落功能、开头结尾和续写。",
        "board": "writing", "mode": "essay",
        "prompts": ["指导性写作 25 分结构", "续写怎么埋伏笔", "帮我改一段开头"],
        "empty_title": "先定每一段要干什么",
        "empty_sub": "发题目、你的作文或一段开头，刘老师按上海阅卷尺度改。",
        "placeholder": "例如：这篇指导性写作的开头能得几分？",
    },
    {
        "key": "summary", "nav": "概要", "icon": "概",
        "eyebrow": "CHAT · 概要", "title": "概要，把细节合并成要点",
        "subtitle": "找主题句、合并同类项、60 词成文。",
        "board": "summary", "mode": "summary",
        "prompts": ["概要写作怎么找要点", "60 词怎么合并", "给我一篇概要练习"],
        "empty_title": "先找主题句和 3 个要点",
        "empty_sub": "发原文或你的概要，刘老师按要点覆盖、语言、衔接、字数四项改。",
        "placeholder": "例如：这段原文的概要要点是哪几个？",
    },
    {
        "key": "listening", "nav": "听说", "icon": "听",
        "eyebrow": "CHAT · 听说", "title": "听说，先练场景词块",
        "subtitle": "人机对话场景、复述、语音细节。",
        "board": "listening", "mode": "listen",
        "prompts": ["听说测试流程", "机场场景高频词", "复述怎么练"],
        "empty_title": "把场景词块说顺",
        "empty_sub": "选一个场景，刘老师给你词块、短对话和复述练习。",
        "placeholder": "例如：餐厅场景会考哪些表达？",
    },
]


class NavButton(QToolButton):
    def __init__(self, board: dict, parent=None):
        super().__init__(parent)
        self.board = board
        self.setObjectName("nav")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.setIcon(make_nav_icon(board["icon"]))
        self.setIconSize(QSize(22, 22))
        self.setText("  " + board["nav"])
        self.setFixedHeight(30)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)


class MainWindow(QMainWindow):
    def __init__(self, client: ApiClient, store: Store, backend: Backend | None = None):
        super().__init__()
        self.client = client
        self.store = store
        self.backend = backend
        self.health_worker = None
        self.current_key = "grammar"
        self.setWindowTitle("刘老师 · AI 英语私教")
        self.setWindowIcon(make_nav_icon("刘", TEAL, "#F3EEDF"))
        self.resize(1400, 900)
        self.setMinimumSize(1120, 720)

        root = QWidget()
        self.setCentralWidget(root)
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        # ------------------------------------------------------ 侧栏
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(244)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(15, 18, 15, 16)
        side.setSpacing(8)

        brand = QHBoxLayout()
        brand.setContentsMargins(2, 0, 0, 0)
        brand.setSpacing(9)
        mark = QLabel("刘")
        mark.setObjectName("brandMark")
        mark.setFixedSize(38, 38)
        mark.setAlignment(Qt.AlignCenter)
        brand.addWidget(mark)
        names = QVBoxLayout()
        names.setSpacing(0)
        n = QLabel("英语私教")
        n.setObjectName("brandName")
        s = QLabel("本地 / API · 资料不出电脑")
        s.setObjectName("brandSub")
        names.addWidget(n)
        names.addWidget(s)
        brand.addLayout(names)
        brand.addStretch(1)
        side.addLayout(brand)

        countdown = QFrame()
        countdown.setObjectName("heroCard")
        cl = QVBoxLayout(countdown)
        cl.setContentsMargins(14, 11, 14, 11)
        cl.setSpacing(1)
        kicker = QLabel("2027 上海高考")
        kicker.setObjectName("heroKicker")
        days = (date(2027, 1, 9) - date.today()).days
        big = QLabel(f"{max(days, 0)} 天")
        big.setObjectName("heroDays")
        note = QLabel("2027年1月9日 · 春考")
        note.setObjectName("heroText")
        cl.addWidget(kicker)
        cl.addWidget(big)
        cl.addWidget(note)
        side.addWidget(countdown)

        section_row = QHBoxLayout()
        section_label = QLabel("学习分区")
        section_label.setObjectName("tiny")
        count = QLabel(f"{len(BOARDS)} 个")
        count.setObjectName("tiny")
        section_row.addWidget(section_label)
        section_row.addStretch(1)
        section_row.addWidget(count)
        side.addLayout(section_row)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = {}
        nav_box = QVBoxLayout()
        nav_box.setContentsMargins(0, 0, 0, 0)
        nav_box.setSpacing(0)
        for board in BOARDS:
            btn = NavButton(board)
            btn.clicked.connect(lambda checked=False, k=board["key"]: self.switch_board(k))
            self.nav_group.addButton(btn)
            self.nav_buttons[board["key"]] = btn
            nav_box.addWidget(btn)
        side.addLayout(nav_box)

        side.addStretch(1)

        status_card = QFrame()
        status_card.setObjectName("softCard")
        sl = QVBoxLayout(status_card)
        sl.setContentsMargins(11, 8, 11, 8)
        sl.setSpacing(2)
        self.side_dot = QLabel("●  检查模型…")
        self.side_dot.setStyleSheet(f"color: {MUTED}; font-size: 10px;")
        self.side_model = QLabel("模型 API")
        self.side_model.setObjectName("tiny")
        self.side_model.setWordWrap(True)
        sl.addWidget(self.side_dot)
        sl.addWidget(self.side_model)
        side.addWidget(status_card)

        settings_btn = QPushButton("设置 · 模型 API")
        settings_btn.setObjectName("outline")
        settings_btn.setCursor(Qt.PointingHandCursor)
        settings_btn.clicked.connect(self.open_settings)
        side.addWidget(settings_btn)
        self.api_footer = QLabel(f"API 接口：{client.base.replace('http://', '').replace('https://', '')}")
        self.api_footer.setObjectName("tiny")
        self.api_footer.setAlignment(Qt.AlignCenter)
        side.addWidget(self.api_footer)

        row.addWidget(sidebar)

        # ------------------------------------------------------ 主区域
        main = QWidget()
        main.setStyleSheet(f"background: {BG};")
        mv = QVBoxLayout(main)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(0)

        topbar = QFrame()
        topbar.setObjectName("topbar")
        topbar.setFixedHeight(58)
        tl = QHBoxLayout(topbar)
        tl.setContentsMargins(28, 0, 28, 0)
        tl.setSpacing(8)
        self.top_section = QLabel("语法")
        self.top_section.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {INK};")
        self.top_sub = QLabel("CHAT · 语法")
        self.top_sub.setObjectName("tiny")
        tl.addWidget(self.top_section)
        tl.addWidget(self.top_sub)
        tl.addStretch(1)
        self.status_pill = QLabel("●  模型检查中")
        self.status_pill.setObjectName("statusPill")
        tl.addWidget(self.status_pill)
        self.new_chat_btn = QPushButton("新对话")
        self.new_chat_btn.setObjectName("outline")
        self.new_chat_btn.setCursor(Qt.PointingHandCursor)
        self.new_chat_btn.clicked.connect(self.new_chat)
        tl.addWidget(self.new_chat_btn)
        settings_top = QPushButton("设置")
        settings_top.setObjectName("outline")
        settings_top.setCursor(Qt.PointingHandCursor)
        settings_top.clicked.connect(self.open_settings)
        tl.addWidget(settings_top)
        mv.addWidget(topbar)

        self.stack = QStackedWidget()
        mv.addWidget(self.stack, 1)
        row.addWidget(main, 1)

        self.pages = {}
        for board in BOARDS:
            key = board["key"]
            if key == "grammar_course":
                page = GrammarCoursePage(self.store)
                page.ask_teacher.connect(self.ask_grammar)
            elif key in ("wordlab", "dictation", "rare", "translab"):
                if key == "wordlab":
                    page = WordLabPage(self.client, self.store)
                elif key == "dictation":
                    page = DictationPage(self.client, self.store)
                elif key == "rare":
                    page = RarePage(self.client, self.store)
                else:
                    page = TranslationPage(self.client, self.store)
            else:
                page = ChatPage(board, self.client, self.store)
            self.pages[key] = page
            self.stack.addWidget(page)

        self.switch_board("grammar")
        QTimer.singleShot(400, self.refresh_health)
        self.health_timer = QTimer(self)
        self.health_timer.timeout.connect(self.refresh_health)
        self.health_timer.start(30000)
        self._place_on_primary_screen()

    def _place_on_primary_screen(self):
        """多显示器/虚拟显示器环境下，防止窗口被恢复到屏幕外。"""
        try:
            screen = QApplication.primaryScreen()
            if screen is None:
                return
            avail = screen.availableGeometry()
            w = min(self.width(), max(900, avail.width() - 80))
            h = min(self.height(), max(620, avail.height() - 100))
            self.resize(w, h)
            self.move(
                avail.x() + max(0, (avail.width() - w) // 2),
                avail.y() + max(0, (avail.height() - h) // 2),
            )
        except Exception:
            pass

    # ---------------------------------------------------------- 导航/状态
    def switch_board(self, key: str):
        if key not in self.pages:
            return
        self.current_key = key
        board = next(b for b in BOARDS if b["key"] == key)
        self.stack.setCurrentWidget(self.pages[key])
        self.top_section.setText(board["nav"])
        self.top_sub.setText(board["eyebrow"])
        self.new_chat_btn.setVisible(isinstance(self.pages[key], ChatPage))
        btn = self.nav_buttons.get(key)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)
        page = self.pages[key]
        if hasattr(page, "on_show"):
            try:
                page.on_show()
            except Exception:
                pass

    def new_chat(self):
        page = self.pages.get(self.current_key)
        if isinstance(page, ChatPage):
            page.new_chat()

    def ask_grammar(self, text: str):
        self.switch_board("grammar")
        page = self.pages.get("grammar")
        if isinstance(page, ChatPage):
            page.input.setPlainText(text)
            page.input.setFocus()
            page.input.moveCursor(QTextCursor.End)

    def open_settings(self):
        dialog = SettingsDialog(self.client, self)
        dialog.saved.connect(self.refresh_health)
        dialog.exec()

    def refresh_health(self):
        if self.health_worker is not None:
            return
        self.health_worker = RequestWorker(lambda: self.client.health(), self)
        self.health_worker.ok.connect(self.health_ok)
        self.health_worker.failed.connect(self.health_failed)
        self.health_worker.start()

    def health_ok(self, info):
        self.health_worker = None
        if info.get("llm"):
            model = info.get("model") or "模型在线"
            ctx = info.get("ctx") or 0
            text = f"●  {model}" + (f" · {ctx // 1024}k" if ctx else "")
            self.status_pill.setText(text)
            self.status_pill.setStyleSheet(
                f"background: {SURFACE}; border: 1px solid #B9D3C5; border-radius: 13px; "
                f"padding: 5px 10px; color: {TEAL}; font-size: 11px;"
            )
            self.side_dot.setText("●  模型在线")
            self.side_dot.setStyleSheet(f"color: {TEAL}; font-size: 10px;")
            self.side_model.setText(f"{model} · {ctx // 1024}k" if ctx else model)
        else:
            self.status_pill.setText("●  模型未连接")
            self.status_pill.setStyleSheet(
                f"background: {SURFACE}; border: 1px solid #E4C0B1; border-radius: 13px; "
                f"padding: 5px 10px; color: {ORANGE}; font-size: 11px;"
            )
            self.side_dot.setText("●  模型未连接")
            self.side_dot.setStyleSheet(f"color: {ORANGE}; font-size: 10px;")
            self.side_model.setText("打开“设置 · 模型 API”检查地址")

    def health_failed(self, message):
        self.health_worker = None
        self.status_pill.setText("●  内部服务未就绪")
        self.status_pill.setStyleSheet(
            f"background: {SURFACE}; border: 1px solid #E4C0B1; border-radius: 13px; "
            f"padding: 5px 10px; color: {ORANGE}; font-size: 11px;"
        )
        self.side_dot.setText("●  内部服务未就绪")
        self.side_dot.setStyleSheet(f"color: {ORANGE}; font-size: 10px;")
        self.side_model.setText(message[:80])

    def on_backend_started(self, ok):
        """后台服务结束启动后，更新端口、状态和当前页面。"""
        if self.backend is not None:
            self.client.base = f"http://127.0.0.1:{self.backend.port}"
            self.api_footer.setText(
                f"API 接口：{self.client.base.replace('http://', '').replace('https://', '')}"
            )
        if not ok:
            self.health_failed((self.backend.error if self.backend else "") or "内部服务未启动")
            QTimer.singleShot(
                0,
                lambda: QMessageBox.warning(
                    self, "内部服务未启动",
                    ((self.backend.error if self.backend else "") or "未知错误")
                    + "\n\n窗口仍可打开，但聊天和批改会不可用。\n"
                    "请关闭其他“AI英语私教”进程后重试，或查看 logs/desktop.log。",
                ),
            )
            return
        # 启动早期可能已经有一个按旧端口发出的健康检查；它失败后不能一直占着 worker，
        # 否则后端已经就绪，界面还会停在“模型未连接”。
        if self.health_worker is not None:
            try:
                self.health_worker.stop()
            except Exception:
                pass
            self.health_worker = None
        self.refresh_health()
        page = self.pages.get(self.current_key)
        if page is not None and hasattr(page, "on_show"):
            try:
                page.on_show()
            except Exception:
                pass

    def closeEvent(self, event):
        try:
            self.store.save()
        except Exception:
            pass
        for page in getattr(self, "pages", {}).values():
            if hasattr(page, "stop_workers"):
                try:
                    page.stop_workers()
                except Exception:
                    pass
        if self.backend is not None:
            self.backend.stop()
        super().closeEvent(event)


def _acquire_single_instance():
    """Windows 命名互斥体：避免重复双击开出多个进程。"""
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
        handle = kernel32.CreateMutexW(None, False, "Local\\AI_English_Tutor_2027")
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            if handle:
                kernel32.CloseHandle(ctypes.c_void_p(handle))
            return None
        return handle or "unavailable"
    except Exception:
        return "unavailable"


def _activate_existing_window():
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.FindWindowW.restype = ctypes.c_void_p
        user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
        hwnd = user32.FindWindowW(None, "刘老师 · AI 英语私教")
        if hwnd:
            user32.ShowWindow(ctypes.c_void_p(hwnd), 9)  # SW_RESTORE
            user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
            return True
    except Exception:
        pass
    return False


def _close_boot_splash():
    """关闭 PyInstaller 在 Python 启动前显示的原生启动图。"""
    try:
        import pyi_splash  # type: ignore
        pyi_splash.close()
    except Exception:
        pass


def main():
    app = QApplication(sys.argv)
    apply_theme(app)
    app.setApplicationName("刘老师 · AI 英语私教")

    mutex = _acquire_single_instance()
    if mutex is None:
        if not _activate_existing_window():
            QMessageBox.information(
                None, "软件已在运行",
                "已经有一个“刘老师 · AI 英语私教”在启动或运行。\n\n"
                "如果看不到窗口，请先等几秒；仍然没有窗口的话，"
                "在任务管理器里结束所有“AI英语私教”进程，再重新打开。",
            )
        return 0
    app._single_instance_mutex = mutex

    log("[START] 桌面程序开始启动")
    splash = StartSplash()
    app._start_splash = splash
    splash.show()
    app.processEvents()
    _close_boot_splash()

    backend = Backend()
    threading.Thread(target=backend.start, daemon=True, name="tutor-boot").start()

    def build_window():
        try:
            client = ApiClient(f"http://127.0.0.1:{backend.port}")
            window = MainWindow(client, Store(), backend)
            app._main_window = window
            window.show()
            window.raise_()
            window.activateWindow()
            splash.finish()
            log("[START] 主窗口已显示，后台服务继续启动")

            def poll_backend():
                if not window.isVisible():
                    return
                if backend.done:
                    window.on_backend_started(not bool(backend.error))
                    return
                QTimer.singleShot(200, poll_backend)

            QTimer.singleShot(200, poll_backend)
        except Exception as exc:
            log("[START] 主窗口创建失败：" + traceback.format_exc())
            try:
                splash.close()
            except Exception:
                pass
            QMessageBox.critical(None, "启动失败", f"主窗口创建失败：\n{exc}")
            app.quit()

    # 先让启动动画完整播放一小段，再创建主窗口；窗口准备期间动画仍在。
    QTimer.singleShot(900, build_window)
    sys.exit(app.exec())
