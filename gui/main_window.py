from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QUrl, QSettings
from PyQt6.QtGui import QDesktopServices, QGuiApplication
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QFrame,
    QLabel, QPushButton, QLineEdit, QTextEdit, QMessageBox,
    QFormLayout, QStackedWidget, QSizePolicy
)

from core.worker import BotWorker
from core.hwid import get_hwid
from core.license import validate_token
from ui.styles import STYLE_SHEET


BOT_LINK = "https://t.me/paygetcource_bot?start=app"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GetCourse Helper")
        self.setMinimumSize(1020, 720)

        self.license_token: str | None = None
        self.current_pack_folder: Path | None = None
        self.worker: BotWorker | None = None

        self.settings = QSettings("Lowstence", "GetCourseHelper")

        root = QWidget()
        root.setStyleSheet(STYLE_SHEET)
        self.setCentralWidget(root)

        shell = QFrame(objectName="AppShell")
        shell_layout = QHBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(shell)

        # =========================
        # Sidebar
        # =========================
        self.sidebar = QFrame(objectName="Sidebar")
        self.sidebar.setFixedWidth(240)
        sb = QVBoxLayout(self.sidebar)
        sb.setContentsMargins(16, 16, 16, 16)
        sb.setSpacing(10)

        app_title = QLabel("GetCourse Helper", objectName="AppTitle")
        sb.addWidget(app_title)

        sb.addSpacing(6)

        self.nav_activation = QPushButton("🔐 Активация", objectName="NavBtn")
        self.nav_activation.setProperty("active", "true")
        self.nav_activation.clicked.connect(lambda: self.set_page(0))
        sb.addWidget(self.nav_activation)

        self.nav_control = QPushButton("⚙️ Управление", objectName="NavBtn")
        self.nav_control.setProperty("active", "false")
        self.nav_control.clicked.connect(lambda: self.set_page(1))
        sb.addWidget(self.nav_control)

        sb.addStretch(1)

        self.badge = QLabel("Не активировано", objectName="BadgeWarn")
        sb.addWidget(self.badge)

        shell_layout.addWidget(self.sidebar)

        # =========================
        # Content
        # =========================
        content = QFrame(objectName="Page")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(18, 18, 18, 18)
        content_layout.setSpacing(14)

        # Topbar
        topbar = QFrame(objectName="Topbar")
        tb = QHBoxLayout(topbar)
        tb.setContentsMargins(0, 0, 0, 10)
        tb.setSpacing(10)

        self.top_title = QLabel("Активация", objectName="H2")
        tb.addWidget(self.top_title)
        tb.addStretch(1)

        self.btn_open_bot = QPushButton("Открыть бота", objectName="Ghost")
        self.btn_open_bot.clicked.connect(self.open_buy_link)
        tb.addWidget(self.btn_open_bot)

        self.btn_reset = QPushButton("Сбросить токен", objectName="Danger")
        self.btn_reset.clicked.connect(self.reset_token)
        self.btn_reset.setEnabled(False)
        tb.addWidget(self.btn_reset)

        content_layout.addWidget(topbar)

        # Pages
        self.pages = QStackedWidget()
        content_layout.addWidget(self.pages, 1)

        self.page_activation = self.build_activation_page()
        self.page_control = self.build_control_page()

        self.pages.addWidget(self.page_activation)
        self.pages.addWidget(self.page_control)

        shell_layout.addWidget(content, 1)

        # start locked
        self.lock_ui()
        self.try_autoload_token()

    # =========================
    # Pages
    # =========================
    def build_activation_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(0, 0, 0, 0)

        card = QFrame(objectName="Card")
        card.setFixedWidth(640)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 22, 22, 22)
        cl.setSpacing(12)

        cl.addWidget(QLabel("Активация", objectName="H1"))
        cl.addWidget(QLabel("Скопируй HWID → отправь боту → вставь токен", objectName="Muted"))

        hwid_row = QHBoxLayout()
        hwid_row.setSpacing(10)

        hwid_row.addWidget(QLabel("HWID:", objectName="H2"))

        self.hwid_value = QLabel(get_hwid())
        self.hwid_value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.hwid_value.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        hwid_row.addWidget(self.hwid_value, 1)

        btn_copy = QPushButton("Скопировать", objectName="Ghost")
        btn_copy.clicked.connect(self.copy_hwid)
        hwid_row.addWidget(btn_copy)

        cl.addLayout(hwid_row)

        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("Токен из Telegram-бота (AAA.BBB)")
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
        cl.addWidget(self.token_input)

        token_btn_row = QHBoxLayout()
        token_btn_row.setSpacing(10)

        self.btn_toggle_token = QPushButton("Показать токен", objectName="Ghost")
        self.btn_toggle_token.clicked.connect(self.toggle_token_visibility)
        token_btn_row.addWidget(self.btn_toggle_token)

        token_btn_row.addStretch(1)

        self.btn_activate = QPushButton("Активировать")
        self.btn_activate.clicked.connect(self.activate)
        token_btn_row.addWidget(self.btn_activate)

        cl.addLayout(token_btn_row)

        cl.addWidget(QLabel("Токен сохраняется на этом ПК автоматически.", objectName="Muted"))

        layout.addWidget(card)
        return page

    def build_control_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        card = QFrame(objectName="Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 22, 22, 22)
        cl.setSpacing(12)

        cl.addWidget(QLabel("Панель управления", objectName="H1"))
        cl.addWidget(QLabel("Заполни данные и запускай. Chrome не закрывай во время работы.", objectName="Muted"))

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.email_input = QLineEdit()
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.fullname_input = QLineEdit()
        self.group_input = QLineEdit()

        self.email_input.setPlaceholderText("example@mail.com")
        self.password_input.setPlaceholderText("••••••••")
        self.fullname_input.setPlaceholderText("Иван Иванов")
        self.group_input.setPlaceholderText("ИС-13")

        form.addRow("Email:", self.email_input)
        form.addRow("Пароль:", self.password_input)
        form.addRow("Имя Фамилия:", self.fullname_input)
        form.addRow("Группа:", self.group_input)
        cl.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.start_btn = QPushButton("Запустить")
        self.start_btn.clicked.connect(self.start_worker)
        btn_row.addWidget(self.start_btn)

        self.pause_btn = QPushButton("Продолжить", objectName="Ghost")
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.pause_btn.setEnabled(False)
        btn_row.addWidget(self.pause_btn)

        self.open_folder_btn = QPushButton("Открыть папку урока", objectName="Ghost")
        self.open_folder_btn.clicked.connect(self.open_current_folder)
        self.open_folder_btn.setEnabled(False)
        btn_row.addWidget(self.open_folder_btn)

        cl.addLayout(btn_row)

        self.log = QTextEdit(objectName="Log")
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(240)
        cl.addWidget(self.log)

        layout.addWidget(card)
        return page

    # =========================
    # Navigation / states
    # =========================
    def set_page(self, idx: int):
        self.pages.setCurrentIndex(idx)
        self.nav_activation.setProperty("active", "true" if idx == 0 else "false")
        self.nav_control.setProperty("active", "true" if idx == 1 else "false")
        self.nav_activation.style().unpolish(self.nav_activation)
        self.nav_activation.style().polish(self.nav_activation)
        self.nav_control.style().unpolish(self.nav_control)
        self.nav_control.style().polish(self.nav_control)
        self.top_title.setText("Активация" if idx == 0 else "Управление")

    def lock_ui(self):
        self.badge.setText("Не активировано")
        self.badge.setObjectName("BadgeWarn")
        self.badge.style().unpolish(self.badge)
        self.badge.style().polish(self.badge)

        self.btn_reset.setEnabled(False)
        self.nav_control.setEnabled(False)
        self.set_page(0)

    def unlock_ui(self):
        self.badge.setText("Активировано")
        self.badge.setObjectName("BadgeOk")
        self.badge.style().unpolish(self.badge)
        self.badge.style().polish(self.badge)

        self.btn_reset.setEnabled(True)
        self.nav_control.setEnabled(True)
        self.set_page(1)

    # =========================
    # Activation logic
    # =========================
    def copy_hwid(self):
        QGuiApplication.clipboard().setText(get_hwid())
        QMessageBox.information(self, "Скопировано", "HWID скопирован в буфер обмена.")

    def open_buy_link(self):
        QDesktopServices.openUrl(QUrl(BOT_LINK))

    def toggle_token_visibility(self):
        if self.token_input.echoMode() == QLineEdit.EchoMode.Password:
            self.token_input.setEchoMode(QLineEdit.EchoMode.Normal)
            self.btn_toggle_token.setText("Скрыть токен")
        else:
            self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
            self.btn_toggle_token.setText("Показать токен")

    def try_autoload_token(self):
        saved = (self.settings.value("license_token", "") or "").strip()
        if not saved:
            return
        hwid = get_hwid()
        try:
            if validate_token(saved, hwid):
                self.license_token = saved
                self.unlock_ui()
                self.append_log("✅ Лицензия активирована автоматически.")
        except Exception:
            return

    def reset_token(self):
        self.settings.remove("license_token")
        self.license_token = None
        self.token_input.setText("")
        self.lock_ui()
        QMessageBox.information(self, "Ок", "Токен сброшен. Активируй заново.")

    def activate(self):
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

        if not ok:
            QMessageBox.warning(self, "Ошибка", "Токен неверный или не подходит под этот HWID.")
            return

        self.settings.setValue("license_token", token)
        self.license_token = token
        self.unlock_ui()
        QMessageBox.information(self, "Успех", "Лицензия активирована!")

    # =========================
    # Worker logic
    # =========================
    def append_log(self, text: str):
        if hasattr(self, "log") and self.log:
            self.log.append(text)

    def start_worker(self):
        if not self.license_token:
            QMessageBox.warning(self, "Нужно активировать", "Сначала активируйте лицензию.")
            return

        email = (self.email_input.text() or "").strip()
        password = (self.password_input.text() or "").strip()
        fullname = (self.fullname_input.text() or "").strip()
        group = (self.group_input.text() or "").strip()

        if not email or not password:
            QMessageBox.warning(self, "Ошибка", "Заполните Email и Пароль.")
            return
        if not fullname or not group:
            QMessageBox.warning(self, "Ошибка", "Заполните Имя Фамилия и Группа (для DOCX).")
            return
        if self.worker is not None:
            QMessageBox.information(self, "Уже запущено", "Процесс уже запущен.")
            return

        cfg = {
            "email": email,
            "password": password,
            "student_name": fullname,
            "group_name": group,
            "ollama_url": "http://localhost:11434",
            "ollama_model": "llama3:latest",
            "require_ollama": True,
        }

        self.worker = BotWorker(cfg)
        self.worker.log_signal.connect(self.append_log)
        self.worker.paused_signal.connect(self.on_paused)
        self.worker.finished_signal.connect(self.on_finished)

        self.worker.start()
        self.start_btn.setEnabled(False)
        self.pause_btn.setEnabled(False)
        self.open_folder_btn.setEnabled(False)
        self.append_log("▶️ Запуск...")

    def toggle_pause(self):
        if not self.worker:
            return
        try:
            self.worker.toggle_pause()
            self.pause_btn.setEnabled(False)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось продолжить: {e}")

    def on_paused(self, lesson_title: str, lesson_url: str, pack_dir: str):
        self.pause_btn.setEnabled(True)
        self.pause_btn.setText("Продолжить")
        self.append_log(f"⏸️ Пауза: {lesson_title}")
        self.append_log(f"🔗 {lesson_url}")

        try:
            p = Path(pack_dir)
            if p.exists():
                self.current_pack_folder = p
                self.open_folder_btn.setEnabled(True)
                self.append_log(f"📁 Папка: {p}")
        except Exception:
            pass

    def on_finished(self):
        self.append_log("✅ Готово")
        self.start_btn.setEnabled(True)
        self.pause_btn.setEnabled(False)
        self.open_folder_btn.setEnabled(False)
        self.worker = None

    def open_current_folder(self):
        if not self.current_pack_folder:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.current_pack_folder)))
