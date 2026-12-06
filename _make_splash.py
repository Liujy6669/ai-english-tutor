# -*- coding: utf-8 -*-
import os
import sys
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication
from desktop_splash import StartSplash

app = QApplication(sys.argv)
splash = StartSplash()
splash.setWindowOpacity(1.0)
splash.show()
app.processEvents()
pix = splash.grab()
# grab() 会按 150% 系统缩放返回 720×450；把 DPR 置 1，避免再次按逻辑尺寸缩小。
pix.setDevicePixelRatio(1.0)
out = os.path.join(os.path.dirname(__file__), "assets", "splash.png")
os.makedirs(os.path.dirname(out), exist_ok=True)
# PyInstaller 的原生 splash 不处理透明通道，先把整张图铺成墨绿底，避免出现品红。
canvas = QPixmap(pix.size())
canvas.fill(QColor("#0A352B"))
p = QPainter(canvas)
p.drawPixmap(0, 0, pix)
p.end()
canvas.save(out, "PNG")
print(out, canvas.width(), canvas.height())
splash.close()
