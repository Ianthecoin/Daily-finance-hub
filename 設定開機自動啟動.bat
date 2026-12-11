@echo off
chcp 65001 >nul
title 設定開機自動啟動 - 每日財經看板
echo ========================================================
echo   ⚙️ 正在為您設定「Windows 開機自動啟動」每日財經看板...
echo ========================================================
echo.

set "STARTUP_FOLDER=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "TARGET_BAT=%~dp0啟動網站.bat"
set "SHORTCUT_VBS=%TEMP%\create_finance_hub_startup.vbs"

echo Set oWS = WScript.CreateObject("WScript.Shell") > "%SHORTCUT_VBS%"
echo sLinkFile = "%STARTUP_FOLDER%\每日財經看板_自動推播.lnk" >> "%SHORTCUT_VBS%"
echo Set oLink = oWS.CreateShortcut(sLinkFile) >> "%SHORTCUT_VBS%"
echo oLink.TargetPath = "%TARGET_BAT%" >> "%SHORTCUT_VBS%"
echo oLink.WorkingDirectory = "%~dp0" >> "%SHORTCUT_VBS%"
echo oLink.WindowStyle = 7 >> "%SHORTCUT_VBS%"
echo oLink.Description = "每日財經資訊與研究看板自動推播服務" >> "%SHORTCUT_VBS%"
echo oLink.Save >> "%SHORTCUT_VBS%"

cscript /nologo "%SHORTCUT_VBS%"
del "%SHORTCUT_VBS%" 2>nul

echo ✅ 設定成功！
echo.
echo 電腦每次開機時，就會在背景自動啟動【每日財經資訊與研究看板】，
echo 並在設定時間自動將當日晨報推播至您的 Discord 頻道！
echo.
pause
