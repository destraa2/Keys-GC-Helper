from __future__ import annotations

import re
import requests


class OllamaClient:
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3:latest"):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.session = requests.Session()

    def _generate(self, prompt: str, timeout: int = 220) -> str:
        payload = {"model": self.model, "prompt": prompt, "stream": False}
        r = self.session.post(f"{self.base_url}/api/generate", json=payload, timeout=timeout)
        r.raise_for_status()
        data = r.json()
        return (data.get("response") or "").strip()

    def _postprocess(self, text: str) -> str:
        """
        Лёгкая чистка типичных "нечеловечных" хвостов.
        Не меняет смысл, только убирает мусорные фразы/тайминги/повторы.
        """
        t = (text or "").strip()

        # убрать тайминги вида "(5 минут)", "(40 минут)"
        t = re.sub(r"\(\s*\d+\s*(мин(ут)?|minutes?)\s*\)", "", t, flags=re.IGNORECASE)

        # убрать "Конспект лекции:" в начале
        t = re.sub(r"^\s*конспект\s+лекции\s*:\s*", "", t, flags=re.IGNORECASE)

        # подправить странное "Нам надеюсь" -> "Надеюсь"
        t = re.sub(r"\bНам\s+надеюсь\b", "Надеюсь", t, flags=re.IGNORECASE)

        # убрать двойные пустые строки
        t = re.sub(r"\n{3,}", "\n\n", t)

        return t.strip()

    def generate_lecture_notes(self, lesson_title: str, materials: list[str]) -> str:
        """
        Генерирует КОНСПЕКТ (как у студента), без таймингов и без "в этой лекции мы будем".
        """
        mats = ", ".join(materials) if materials else "учебный материал преподавателя (PDF/файл урока)"

        prompt = f"""
Ты пишешь КОНСПЕКТ занятия от лица студента (человеческий стиль), по теме ниже.
Важно: это НЕ сценарий урока и НЕ план по минутам.

ОБЯЗАТЕЛЬНЫЕ ПРАВИЛА:
1) НЕ используй тайминги и форматы типа "Введение (5 минут)".
2) НЕ пиши фразы: "в этой лекции мы будем", "мы рассмотрим", "данная лекция посвящена".
3) НЕ давай инструкций вроде "откройте/перейдите/ответьте/прикрепите".
4) Пиши естественно и предметно: определения + объяснения + 1–2 коротких примера.
5) Минимум воды. Без финальных пожеланий ("надеюсь вы будете…").
6) Язык: русский. Термины допускаются, но если англ. — добавь русское пояснение в скобках.

СТРУКТУРА (строго):
- Ключевые понятия (5–10 пунктов)
- Основное (4–7 абзацев): раскрыть тему связно
- Короткие примеры/заметки (2–4 пункта)
- Итоги (2–4 предложения)

ТЕМА:
{lesson_title}

МАТЕРИАЛЫ:
{mats}

НАПИШИ ТОЛЬКО ТЕКСТ КОНСПЕКТА (без заголовков "Конспект лекции:", без списков минут).
""".strip()

        raw = self._generate(prompt)
        return self._postprocess(raw)
