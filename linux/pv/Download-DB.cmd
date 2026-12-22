@echo off
setlocal
pushd "%~dp0" || exit /b 1
echo PV GameSub 1.1.4 - official database ZIPs for offline import
echo 1  Radio + Music (87 MB)
echo 2  Radio + Music + NPC (170 MB)
echo 3  All, including Police (2.18 GB)
echo 4  Full database with story lyrics (4.67 GiB, 3 parts)
echo 5  Cancel
choice /c 12345 /n /m "Choose 1-5: "
set mode=%errorlevel%
if %mode% GEQ 5 goto done
if %mode% LSS 1 goto done
set "base=https://github.com/jimokulou2-ops/gamesub-overlay/releases/download/localizationplus-db-2026.12.7/"
if %mode% EQU 4 goto full
if not exist "GameSub-DB" mkdir "GameSub-DB"
cd "GameSub-DB" || goto fail
call :get "LocalizationPlus-Database-Radio-2026.12.7.zip" "752cbc5989043e1823670ee5f25161eb730424a6d623ffcccd90371cb5705186" 36241317 || goto fail
call :get "LocalizationPlus-Database-Music-2026.12.7.zip" "b8fa55e98699c6a19a0a9612b8650a69946d120b3231d70df1e56ea6a59be3d8" 50673095 || goto fail
if %mode% LSS 2 goto success
call :get "LocalizationPlus-Database-NPC-2026.12.7.zip" "59e95a3fbc1a602ab12f02780d0c74ffccabf9b3a3e5015f47881e62a3efc991" 83148109 || goto fail
if %mode% LSS 3 goto success
call :get "LocalizationPlus-Database-Police-2026.12.7.zip" "9b7c8893a8080e6ed0accdd86ebab10e4b767629dffe839b774e8fa066429721" 2003592198 || goto fail
goto success
:full
if not exist "GameSub-Full" mkdir "GameSub-Full"
cd "GameSub-Full" || goto fail
set "base=https://github.com/liusihang/Veyra-LocalizationPlus/releases/download/v2.2.5.9/"
call :get "Veyra-LocalizationPlus-2.2.5.9-NVIDIA-Full-Windows-x64.zip.001" "77334fb2b68aed89226b6058ce5d2187d0cca661871447dc54422b2833bb155a" 1887436800 || goto fail
call :get "Veyra-LocalizationPlus-2.2.5.9-NVIDIA-Full-Windows-x64.zip.002" "58c4e4b5c4e834e0b722970e174d37029e2143b7ba3b5f2d007acae4d4fd9b49" 1887436800 || goto fail
call :get "Veyra-LocalizationPlus-2.2.5.9-NVIDIA-Full-Windows-x64.zip.003" "96675b5e2210c3cd5d4461f489c6824235ec67c2e3e057313aca6085948a9c7d" 1242689553 || goto fail
:success
echo Ready. Import the downloaded folder in PV GameSub on SteamOS.
goto done
:get
set "archive=%~1"
set "expected=%~2"
set "part=%archive%.part"
if exist "%archive%" (
    set "candidate=%archive%"
    call :verify && exit /b 0
    echo Existing ZIP failed verification. Move it aside before retrying.
    exit /b 1
)
echo %archive%
if exist "%part%" for %%i in ("%part%") do if %%~zi==%~3 goto hash
curl.exe -q -fL --proto "=https" --retry 2 -C - -o "%part%" "%base%%archive%" || exit /b 1
:hash
set "candidate=%part%"
call :verify || (echo Checksum failed. Remove the .part file before retrying. & exit /b 1)
move /-Y "%part%" "%archive%" || exit /b 1
exit /b 0
:verify
powershell.exe -NoProfile -NonInteractive -Command "if((Get-FileHash -LiteralPath $env:candidate -Algorithm SHA256 -ErrorAction Stop).Hash -ne $env:expected){exit 1}"
exit /b %errorlevel%
:fail
echo Download incomplete. Retry to resume.
:done
popd
pause
