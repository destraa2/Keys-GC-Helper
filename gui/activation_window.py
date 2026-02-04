from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox, QHBoxLayout

from core.hwid import get_hwid
from core.license import validate_token

class ActivationWindow(QWidget):
    def __init__(self, on_activated_callback):
        super().__init__()
        self.on_activated_callback = on_activated_callback
        self.setWindowTitle("Активация")
        self.setFixedSize(520, 260)

        layout = QVBoxLayout(self)

        title = QLabel("Введите лицензионный токен из Telegram-бота")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("TitleLabel")
        layout.addWidget(title)

        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("Токен (пример: AAA...BBB.CCC...DDD)")
        layout.addWidget(self.token_input)

        hwid_row = QHBoxLayout()
        self.hwid_label = QLabel(f"Ваш HWID: {get_hwid()}")
        self.hwid_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        hwid_row.addWidget(self.hwid_label)

        copy_btn = QPushButton("Скопировать HWID")
        copy_btn.clicked.connect(self.copy_hwid)
        hwid_row.addWidget(copy_btn)

        layout.addLayout(hwid_row)

        btn_row = QHBoxLayout()
        self.activate_btn = QPushButton("Активировать")
        self.activate_btn.clicked.connect(self.try_activate)
        btn_row.addWidget(self.activate_btn)

        layout.addLayout(btn_row)

        hint = QLabel("HWID нужен боту для привязки лицензии к вашему устройству.")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setObjectName("HintLabel")
        layout.addWidget(hint)

    def copy_hwid(self):
        QGuiApplication.clipboard().setText(get_hwid())
        QMessageBox.information(self, "Скопировано", "HWID скопирован в буфер обмена.")

    def try_activate(self):
        token = (self.token_input.text() or "").strip()
        hwid = get_hwid()

        try:
            ok = validate_token(token, hwid)
        except Exception as e:
            QMessageBox.critical(
                self,
                "Ошибка конфигурации",
                "В приложении не настроен PUBLIC_KEY_B64 (публичный ключ бота).\n"
                f"Детали: {e}",
            )
            return

        if ok:
            QMessageBox.information(self, "Успех", "Лицензия активирована!")
            self.on_activated_callback(token)
        else:
            QMessageBox.warning(self, "Ошибка", "Токен неверный или не подходит под этот HWID.")
