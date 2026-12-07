@echo off
chcp 65001 >nul
echo === Установка зависимостей и сборка ArendaAvto.exe ===
python -m pip install --upgrade pip
pip install -r requirements.txt
pyinstaller --onefile --name ArendaAvto --add-data "src/templates;src/templates" src/main.py
echo.
echo Готово! Исполняемый файл находится в папке dist\ArendaAvto.exe
pause
