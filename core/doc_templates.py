from __future__ import annotations

from pathlib import Path
from datetime import datetime

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH


def create_docx_template(
    output_path: str | Path,
    lesson_title: str,
    lesson_url: str,      # намеренно не используется
    lecture_notes: str,   # готовый конспект от ИИ
    student_name: str = "",
    group_name: str = "",
    materials: list[str] | None = None,
) -> Path:
    """
    DOCX без "КОНСПЕКТ ФАЙЛА ПРЕПОДАВАТЕЛЯ".
    Только нормальный текст конспекта.
    """

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # базовый стиль
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(12)

    # ---- Имя Фамилия — Группа (справа сверху)
    header = " — ".join(x for x in [student_name.strip(), group_name.strip()] if x)
    if header:
        p = doc.add_paragraph(header)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    # ---- Дата
    now = datetime.now()
    doc.add_paragraph(f"Дата: {now.strftime('%d.%m.%Y %H:%M')}")

    doc.add_paragraph("")

    # ---- Тема занятия
    doc.add_paragraph("Тема занятия:")
    doc.add_paragraph(lesson_title.strip())

    doc.add_paragraph("")

    # ---- Сам конспект (БЕЗ ЗАГОЛОВКА)
    if lecture_notes.strip():
        for block in lecture_notes.split("\n\n"):
            doc.add_paragraph(block.strip())
    else:
        doc.add_paragraph("")

    # ---- Материалы
    if materials:
        doc.add_paragraph("")
        doc.add_paragraph("Материалы:")
        for m in materials:
            doc.add_paragraph(f"- {m}")

    doc.save(str(output_path))
    return output_path
