\# GetCourse Homework Automation Tool



GUI-приложение для автоматической сдачи домашних заданий на платформе GetCourse.



\## Что делает программа



\- Автоматический вход в аккаунт

\- Поиск нужного курса / урока

\- Заполнение текстовых ответов

\- Прикрепление файлов (если требуется)

\- Отправка домашки

\- Показывает прогресс и ошибки



\## Технологии



\- Python 3.10+

\- PyQt6 / PySide6 (графический интерфейс)

\- Selenium + webdriver-manager

\- python-dotenv



\## Установка



```bash

git clone https://github.com/destraa2/getcourse-homework-automation.git

cd getcourse-homework-automation



\# виртуальное окружение

python -m venv venv

source venv/bin/activate      # Windows → venv\\Scripts\\activate



\# зависимости

pip install -r requirements.txt

