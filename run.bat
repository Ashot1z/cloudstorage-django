@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist venv (
    echo Создаю виртуальное окружение...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo Устанавливаю зависимости...
    pip install -r requirements.txt
) else (
    call venv\Scripts\activate.bat
)

if not exist db.sqlite3 (
    echo Применяю миграции...
    python manage.py migrate
)

echo Запускаю сервер: http://127.0.0.1:8000/
python manage.py runserver
pause