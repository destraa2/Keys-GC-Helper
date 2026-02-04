from __future__ import annotations

import time
import threading
import traceback
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from core.llm import OllamaClient
from core.doc_templates import create_docx_template


SKIP_TRAINING_KEYWORDS = [
    "доступные тренинги",
    "расписание звонков на 2025-2026 уч.год",
    "расписание занятий на 2025-2026 уч.год",
    "ссылки на вкс",
    "график ликвидации задолженностей",
    "английский",
    "иностранный язык",
    "Иностранный язык в профессиональной",
    "деятельности ИС-13 2025",
]


class BotWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()
    paused_signal = pyqtSignal(str, str, str)  # title, url, pack_dir

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.driver = None

        self._stop = False
        self._resume_event = threading.Event()

    # ================= CONTROL =================
    def request_stop(self):
        self._stop = True
        self._resume_event.set()
        try:
            if self.driver:
                self.driver.quit()
        except Exception:
            pass

    def toggle_pause(self):
        # UI calls this to continue
        self._resume_event.set()

    def _log(self, msg: str):
        self.log_signal.emit(msg)

    # ================= OLLAMA CHECK =================
    def _check_ollama(self, base_url: str, model: str) -> tuple[bool, str]:
        import requests
        base_url = (base_url or "").rstrip("/")
        if not base_url:
            return False, "Не задан URL Ollama."

        try:
            r = requests.get(f"{base_url}/api/tags", timeout=3)
            r.raise_for_status()
            data = r.json()
            models = [m.get("name", "") for m in (data.get("models") or [])]

            if model in models:
                return True, "Ollama доступна, модель найдена."
            prefix = model.split(":", 1)[0]
            if any(x.startswith(prefix + ":") or x == prefix for x in models):
                return True, "Ollama доступна, модель найдена (по префиксу)."

            return False, (
                "Ollama доступна, но модель не найдена.\n"
                f"Нужна модель: {model}\n"
                "Скачай:\n"
                f"  ollama pull {model}"
            )
        except Exception as e:
            return False, f"Ollama недоступна по {base_url} ({type(e).__name__}: {e})"

    # ================= LOGIN =================
    def _login_if_needed(self, email: str, password: str) -> bool:
        cur = (self.driver.current_url or "")
        if "/cms/system/login" not in cur:
            return True

        self._log("[INFO] Авторизация…")
        wait = WebDriverWait(self.driver, 20)

        email_css = (
            "input[type='email'],"
            "input[name='email'], input[name='Email'],"
            "input[name='login'], input[name='Login'],"
            "input[id*='email'], input[id*='login'],"
            "input[placeholder*='Email'], input[placeholder*='почт'], input[placeholder*='Логин']"
        )
        pass_css = (
            "input[type='password'],"
            "input[name='password'], input[name='Password'],"
            "input[id*='pass'], input[id*='password'],"
            "input[placeholder*='Пароль'], input[placeholder*='пароль']"
        )
        submit_css = "button[type='submit'], input[type='submit'], button"

        switched = False
        try:
            for fr in self.driver.find_elements(By.TAG_NAME, "iframe")[:8]:
                try:
                    self.driver.switch_to.frame(fr)
                    self.driver.find_element(By.CSS_SELECTOR, "input[type='password']")
                    switched = True
                    self._log("[INFO] Форма логина в iframe ✅")
                    break
                except Exception:
                    self.driver.switch_to.default_content()
        except Exception:
            self.driver.switch_to.default_content()

        try:
            email_el = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, email_css)))
            pass_el = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, pass_css)))
        except TimeoutException:
            try:
                self.driver.switch_to.default_content()
                email_el = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, email_css)))
                pass_el = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, pass_css)))
            except Exception:
                self._log("[ERROR] Не найдены поля логина.")
                return False

        try:
            email_el.clear()
        except Exception:
            pass
        email_el.send_keys(email)

        try:
            pass_el.clear()
        except Exception:
            pass
        pass_el.send_keys(password)

        try:
            btn = self.driver.find_element(By.CSS_SELECTOR, submit_css)
            btn.click()
        except Exception:
            pass_el.send_keys("\n")

        if switched:
            try:
                self.driver.switch_to.default_content()
            except Exception:
                pass

        for _ in range(80):
            if self._stop:
                return False
            if "/cms/system/login" not in (self.driver.current_url or ""):
                break
            time.sleep(0.25)

        if "/cms/system/login" in (self.driver.current_url or ""):
            self._log("[ERROR] Логин не прошёл (всё ещё страница входа).")
            return False

        self._log("[DONE] Авторизация успешна.")
        return True

    # ================= COLLECT =================
    def _should_skip_training(self, title: str) -> bool:
        t = (title or "").lower()
        return any(k in t for k in SKIP_TRAINING_KEYWORDS)

    def _collect_trainings(self):
        res, seen = [], set()
        for a in self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/teach/control/stream/view']"):
            href = (a.get_attribute("href") or "").strip()
            if not href or href in seen:
                continue
            seen.add(href)
            title = " ".join(((a.text or "").strip() or href).split())
            if self._should_skip_training(title):
                self._log(f"[SKIP] {title}")
                continue
            res.append((title, href))
        return res

    def _collect_lessons(self):
        res, seen = [], set()
        for a in self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/teach/control/lesson']"):
            href = (a.get_attribute("href") or "").strip()
            if not href or href in seen:
                continue
            seen.add(href)
            title = " ".join(((a.text or "").strip() or href).split())
            res.append((title, href))
        return res

    def _lesson_id(self, url: str) -> str:
        if "id=" in url:
            return url.split("id=", 1)[1].split("&", 1)[0]
        return str(abs(hash(url)))[0:10]

    # ================= EXTRACT MATERIALS =================
    def _extract_materials(self) -> list[str]:
        materials = []
        try:
            for a in self.driver.find_elements(By.CSS_SELECTOR, "a[href]"):
                href = (a.get_attribute("href") or "").strip().lower()
                text = (a.text or "").strip()
                if not text:
                    continue
                if href.endswith((".pdf", ".doc", ".docx", ".zip")):
                    if text not in materials:
                        materials.append(text)
        except Exception:
            pass
        return materials[:10]

    # ================= FILE IN ANSWER =================
    def _has_file(self) -> bool:
        file_exts = [".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip", ".rar", ".png", ".jpg", ".jpeg"]
        hw_blocks = [
            ".lesson-answer", ".homework", ".task-answer", ".answer", ".answer-form",
            ".gc-lesson-answer", ".gc-homework", ".gc-task-answer",
        ]
        attach_selectors = [
            ".attachments a", ".uploaded-files a", ".files a",
            ".file a", ".attachment a", ".upload-list a",
            ".attachments .filename", ".uploaded-files .filename", ".file-name", ".filename",
        ]

        for block_css in hw_blocks:
            try:
                blocks = self.driver.find_elements(By.CSS_SELECTOR, block_css)
            except Exception:
                continue

            for b in blocks[:6]:
                for sel in attach_selectors:
                    try:
                        els = b.find_elements(By.CSS_SELECTOR, sel)
                    except Exception:
                        continue
                    for el in els[:25]:
                        try:
                            txt = (el.text or "").lower().strip()
                        except Exception:
                            txt = ""
                        try:
                            href = (el.get_attribute("href") or "").lower().strip()
                        except Exception:
                            href = ""
                        if any(ext in txt or ext in href for ext in file_exts):
                            self._log("[DEBUG] Файл ответа найден ✅")
                            return True

        self._log("[DEBUG] Файл ответа не найден.")
        return False

    # ================= MAIN =================
    def run(self):
        try:
            email = (self.cfg.get("email") or "").strip()
            password = (self.cfg.get("password") or "").strip()
            student = (self.cfg.get("student_name") or "").strip()
            group = (self.cfg.get("group_name") or "").strip()

            ollama_url = (self.cfg.get("ollama_url") or "http://localhost:11434").strip()
            model = (self.cfg.get("ollama_model") or "llama3:latest").strip()
            require_ollama = bool(self.cfg.get("require_ollama", True))

            if not email or not password:
                self._log("[ERROR] Не заполнены логин/пароль.")
                return

            ok_ollama, msg = self._check_ollama(ollama_url, model)
            if not ok_ollama and require_ollama:
                self._log("[ERROR] Нужна Ollama для генерации конспекта.")
                self._log("[ERROR] " + msg.replace("\n", " | "))
                self._log("[ACTION] Запусти Ollama и скачай модель, затем повтори запуск.")
                return

            llm = OllamaClient(base_url=ollama_url, model=model)

            opts = Options()
            opts.add_argument("--window-size=1400,900")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--no-sandbox")

            self._log("[INFO] Запускаю Chrome…")
            self.driver = webdriver.Chrome(options=opts)

            self.driver.get("https://shtpt.getcourse.ru/teach/control")
            time.sleep(1)

            if not self._login_if_needed(email, password):
                return

            trainings = self._collect_trainings()
            self._log(f"[INFO] Тренингов: {len(trainings)}")
            if not trainings:
                self._log("[ERROR] Тренинги не найдены.")
                return

            for t_title, t_url in trainings:
                if self._stop:
                    break

                self._log(f"[INFO] Открываю тренинг: {t_title}")
                self.driver.get(t_url)
                time.sleep(2)

                lessons = self._collect_lessons()
                self._log(f"[INFO] Уроков найдено: {len(lessons)}")

                for l_title, l_url in lessons:
                    if self._stop:
                        break

                    self._log(f"[INFO] Открываю урок: {l_title}")
                    self.driver.get(l_url)
                    time.sleep(2)

                    if self._has_file():
                        self._log("[DONE] Файл уже есть → пропуск")
                        continue

                    materials = self._extract_materials()

                    lecture_notes = llm.generate_lecture_notes(
                        lesson_title=l_title,
                        materials=materials,
                    )

                    lesson_url = self.driver.current_url
                    lesson_id = self._lesson_id(lesson_url)

                    pack_dir = Path("homework_packs") / f"lesson_{lesson_id}"
                    pack_dir.mkdir(parents=True, exist_ok=True)

                    docx_path = pack_dir / "template.docx"
                    create_docx_template(
                        docx_path,
                        l_title,
                        lesson_url,
                        lecture_notes,
                        student_name=student,
                        group_name=group,
                        materials=materials,
                    )

                    self._log(f"[DONE] DOCX создан: {docx_path.resolve()}")

                    # Pause for user
                    self.paused_signal.emit(l_title, lesson_url, str(pack_dir.resolve()))
                    self._log("[ACTION] Прикрепи DOCX и нажми «Продолжить»")

                    # wait for continue
                    try:
                        self._resume_event.clear()
                        while not self._stop:
                            if self._resume_event.wait(0.3):
                                break
                    finally:
                        pass

                    # ensure browser still alive
                    try:
                        _ = self.driver.current_url
                    except Exception as e:
                        self._log(f"[ERROR] Браузер закрыт/сессия умерла: {type(e).__name__}: {e}")
                        self._log("[ACTION] Перезапусти процесс заново (Chrome не закрывать).")
                        return

            self._log("[DONE] Все уроки обработаны.")

        except Exception as e:
            self._log(f"[ERROR] {type(e).__name__}: {e}")
            self._log(traceback.format_exc())
        finally:
            try:
                if self.driver:
                    self.driver.quit()
            except Exception:
                pass
            self.finished_signal.emit()
