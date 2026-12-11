@echo off
chcp 65001 >nul
title 每日財經資訊與研究看板 (自動推播運作中)
echo ========================================================
echo   📊 正在啟動【每日財經資訊與研究看板】...
echo   🎮 Discord 每日自動推播與排程服務已就緒！
echo ========================================================
echo.

:: 關閉可能在背景殘留佔用 8080 端口的舊 Python 程序
taskkill /F /IM python.exe /T 2>nul

cd /d "%~dp0"

echo [提示] 正在連線更新全球財經與量化數據，完成後將自動為您開啟瀏覽器...
echo [提示] 平時將此視窗「最小化」留在工作列，即可全天候定時自動推播至 Discord！
echo.

"C:\Users\1013i\AppData\Local\Programs\Python\Python314\python.exe" server.py --open-browser
pause
