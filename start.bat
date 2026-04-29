@echo off
echo ========================================
echo    Mahdara Backend — Démarrage
echo ========================================

echo [1/4] Démarrage Redis...
start "Redis" cmd /k "C:\Program Files\Redis\redis-server.exe"
timeout /t 2

echo [2/4] Démarrage Celery Worker...
start "Celery Worker" cmd /k "cd /d C:\Users\HP\Downloads\mahdara_backend && venv\Scripts\activate && celery -A config worker --loglevel=info --pool=solo"
timeout /t 2

echo [3/4] Démarrage Celery Beat...
start "Celery Beat" cmd /k "cd /d C:\Users\HP\Downloads\mahdara_backend && venv\Scripts\activate && celery -A config beat --loglevel=info --scheduler django_celery_beat.schedulers:DatabaseScheduler"
timeout /t 2

echo [4/4] Démarrage Daphne (ASGI + WebSocket)...
start "Daphne" cmd /k "cd /d C:\Users\HP\Downloads\mahdara_backend && venv\Scripts\activate && daphne -b 127.0.0.1 -p 8000 config.asgi:application"

echo ========================================
echo    Tous les services sont lancés !
echo    API: http://127.0.0.1:8000
echo    Swagger: http://127.0.0.1:8000/swagger/
echo    WebSocket: ws://127.0.0.1:8000/ws/
echo ========================================
pause