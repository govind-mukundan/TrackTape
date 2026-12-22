from pathlib import Path
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QFont
from PySide6.QtWidgets import QWidget


class Stereo(QWidget):
    values = (-96,-96)

    def __init__(self):
        super().__init__()
        self.setFixedHeight(50)
        self.setAccessibleName('Stereo peak levels in dBFS')

    def paintEvent(self,event):
        p = QPainter(self)
        p.setFont(QFont('Monospace',9))
        step = (self.width()-86)/48
        for row,db in enumerate(self.values):
            y = 25*row
            p.setPen(QColor('#c0cfdf'))
            p.drawText(0,y+16,'LR'[row])
            p.drawText(self.width()-58,y+16,f'{db:4.0f} dB' if db>-65 else '  — dB')
            for i in range(48):
                color = '#53e0b0' if i<38 else '#ffcd65' if i<45 else '#ff6863'
                p.fillRect(QRectF(20+i*step,y+5,step-2,13),
                           QColor(color if db > -60+1.25*i else '#324255'))


def style(dark):
    bg,card,ink,muted,line,accent = (
        ('#101722','#1c2837','#f4f7fb','#b6c4d4','#3c4a5c','#72e5c1') if dark else
        ('#eef2f6','#ffffff','#162336','#526175','#c9d3df','#006e60'))
    icons = Path(__file__).resolve().parent / "icons"
    return f"""
    QWidget {{ font-family: "DejaVu Sans"; font-size: 13px; color:{ink}; }}
    QWidget#main {{background:{bg};}}
    QLabel#brand {{font-size:23px; font-weight:800; letter-spacing:-1px;}}
    QLabel#muted {{color:{muted};}}
    QLabel#heading {{color:{accent}; font-weight:700; font-size:12px; letter-spacing:1px;}}
    QFrame#deck {{background:#142133; border-radius:15px;}}
    QFrame#deck QLabel {{color:white; background:transparent;}}
    QFrame#deck QLabel#timer {{font: bold 30px "DejaVu Sans Mono";}}
    QFrame#deck QLabel#song {{font-size:18px; font-weight:bold;}}
    QFrame#deck QLabel#detail {{color:#b6c7da;}}
    QFrame#deck QLabel#state {{color:#79edc6; font-weight:bold;letter-spacing:1px;}}
    QFrame#deck QLabel#cover {{background:#253950; color:#7fe8cb; border-radius:9px;font-size:36px;}}
    QPushButton,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit {{
        background:{card}; border:1px solid {line}; border-radius:7px;
        padding:5px 10px; min-height:22px; }}
    QComboBox {{padding-right:22px;}}
    QComboBox::drop-down {{border:0; width:26px;}}
    QComboBox::down-arrow,QSpinBox::down-arrow,QDoubleSpinBox::down-arrow {{
        image:url("{icons}/down.svg");width:12px;height:10px;}}
    QSpinBox::up-arrow,QDoubleSpinBox::up-arrow {{image:url("{icons}/up.svg");width:12px;height:10px;}}
    QSpinBox::up-button,QDoubleSpinBox::up-button,QSpinBox::down-button,QDoubleSpinBox::down-button {{
        width:20px;border:none;background:transparent;}}
    QComboBox QAbstractItemView,QListWidget {{background:{card};color:{ink};selection-background-color:#176d66;selection-color:white;}}
    QPushButton {{font-weight:600;}}
    QPushButton:hover,QComboBox:hover,QSpinBox:focus,QDoubleSpinBox:focus {{border-color:{accent};}}
    QPushButton:disabled,QComboBox:disabled,QSpinBox:disabled,QDoubleSpinBox:disabled {{color:#8391a3;}}
    QPushButton#record {{background:#ff7566; color:#251419; border:0; font-size:15px; min-height:31px;}}
    QPushButton#record:hover {{background:#ff9085;}}
    QPushButton#record:disabled {{background:#a7aeb9;}}
    QTabWidget::pane {{background:{card};border:1px solid {line};border-radius:10px;}}
    QTabBar::tab {{background:transparent;border:0;padding:10px 16px; color:{muted};font-weight:600;}}
    QTabBar::tab:selected {{color:{accent};border-bottom:3px solid {accent};}}
    QProgressBar {{background:{line};border:0;border-radius:3px;}}
    QProgressBar::chunk {{background:#22b48f;}}
    QListWidget {{border:1px solid {line}; border-radius:6px;}}
    QListWidget::item {{padding:6px;}}
    """
