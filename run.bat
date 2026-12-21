@echo off
cd /d "%~dp0"

if not exist venv (
    echo [1/3] Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo [2/3] Installing dependencies...
    pip install -r requirements.txt
) else (
    call venv\Scripts\activate.bat
)

if not exist db.sqlite3 (
    echo Applying migrations...
    python manage.py migrate
)

echo Starting server: http://127.0.0.1:5000/
python manage.py runserver 5000
pause