@echo off
:: Batch script to add custom local domain to Windows hosts file
echo Adding ai-face-recognition-attendance-system.local to Windows hosts file...
net session >nul 2>&1
if %errorLevel% == 0 (
    echo 127.0.0.1 ai-face-recognition-attendance-system.local >> C:\Windows\System32\drivers\etc\hosts
    echo Successfully added custom domain mapping!
    echo You can now open http://ai-face-recognition-attendance-system.local:5000 in your browser.
) else (
    echo ERROR: Administrator permissions required.
    echo Please right-click this script and select "Run as Administrator".
)
pause
