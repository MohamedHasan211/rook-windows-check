@echo off
setlocal EnableDelayedExpansion
title Update Rook to 2.6.11
set "NEWVER=2.6.11"
set "HERE=%~dp0"
set "NEWAPP=%HERE%newapp"
echo.
echo   Rook update, 2.6.11
echo   ------------------
echo   This puts the new version of Rook on this PC.
echo   Nothing of yours is touched: only Rook's own program files.
echo.
if not exist "%NEWAPP%\package.json" (
  echo   STOPPED: the new version is not in this folder.
  echo   Extract the whole zip again, keeping the folder together, then run this file.
  goto end
)
echo   [1 of 5] Looking for Rook on this PC...
set "COUNT=0"
set "FOUND="
for /f "delims=" %%F in ('dir /s /b "%USERPROFILE%\Rook.exe" 2^>nul') do (
  if exist "%%~dpFresources\app\package.json" (
    set /a COUNT+=1
    set "FOUND=%%~dpF"
  )
)
if "%COUNT%"=="0" (
  echo   STOPPED: I could not find Rook on this PC.
  echo   I looked for Rook.exe under %USERPROFILE% with its program folder beside it.
  echo   Nothing was changed.
  goto end
)
if not "%COUNT%"=="1" (
  echo   STOPPED: I found more than one Rook on this PC, and I will not guess which one you use:
  for /f "delims=" %%F in ('dir /s /b "%USERPROFILE%\Rook.exe" 2^>nul') do (
    if exist "%%~dpFresources\app\package.json" echo       %%~dpF
  )
  echo   Nothing was changed.
  goto end
)
echo   Found it: %FOUND%
echo   [2 of 5] Closing Rook and any of its helpers still running...
taskkill /IM Rook.exe /F >nul 2>&1
ping -n 3 127.0.0.1 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%HERE%_stopcore.ps1" "%FOUND%resources" >nul 2>&1
ping -n 3 127.0.0.1 >nul
echo   [3 of 5] Reading the version you have now...
set "OLDVER="
if exist "%FOUND%resources\app\VERSION" set /p OLDVER=<"%FOUND%resources\app\VERSION"
if not defined OLDVER set "OLDVER=unknown"
echo   You have %OLDVER%. Putting in %NEWVER%.
echo   [4 of 5] Keeping a copy of what you have, in case anything goes wrong...
set "KEEP=%FOUND%resources\app.previous-%OLDVER%"
if exist "%KEEP%" rmdir /s /q "%KEEP%"
xcopy "%FOUND%resources\app" "%KEEP%" /E /I /H /Y >nul
if errorlevel 2 (
  echo   STOPPED: the copy could not be made, so nothing was changed. Rook is still %OLDVER%.
  goto end
)
echo   Kept: %KEEP%
echo   [5 of 5] Putting the new version in...
move "%FOUND%resources\app" "%FOUND%resources\app.replacing" >nul 2>&1
if errorlevel 1 (
  echo   STOPPED: Rook's program files are still in use, so nothing was changed.
  echo   Close Rook, and anything that opened it, then run this file again. Rook is still %OLDVER%.
  goto end
)
xcopy "%NEWAPP%" "%FOUND%resources\app" /E /I /H /Y >nul
if errorlevel 2 goto rollback
set "GOTVER="
if exist "%FOUND%resources\app\VERSION" set /p GOTVER=<"%FOUND%resources\app\VERSION"
if not "%GOTVER%"=="%NEWVER%" goto rollback
rmdir /s /q "%FOUND%resources\app.replacing" >nul 2>&1
echo.
echo   Done. Rook is now %NEWVER%.
echo   Starting it...
start "" "%FOUND%Rook.exe"
goto end
:rollback
echo.
echo   The new version did not go in properly, so I am putting back what you had.
if exist "%FOUND%resources\app" rmdir /s /q "%FOUND%resources\app" >nul 2>&1
move "%FOUND%resources\app.replacing" "%FOUND%resources\app" >nul 2>&1
if errorlevel 1 (
  echo   STOPPED: I could not put it back by myself.
  echo   Your previous version is here: %KEEP%
  echo   Copy that folder back to: %FOUND%resources\app
  goto end
)
echo   Nothing changed. Rook is still %OLDVER% and it starts as it did before.
:end
echo.
echo   You can close this window now.
pause
