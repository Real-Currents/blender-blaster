@echo off
:: Install blender-blaster skills, agents, and rules globally into %USERPROFILE%\.claude
:: Run from anywhere: install.bat

setlocal EnableDelayedExpansion

set "BB=%~dp0.claude"
set "GLOBAL=%USERPROFILE%\.claude"

if not exist "%GLOBAL%\skills\"  mkdir "%GLOBAL%\skills"
if not exist "%GLOBAL%\agents\"  mkdir "%GLOBAL%\agents"
if not exist "%GLOBAL%\rules\"   mkdir "%GLOBAL%\rules"

echo Installing blender-blaster -^> %GLOBAL%

:: Skills (symlink each blender-blast-* directory)
for /d %%D in ("%BB%\skills\blender-blast-*") do (
  set "name=%%~nxD"
  set "target=%GLOBAL%\skills\!name!"
  if exist "!target!" (
    echo   skip  skills\!name! (already exists)
  ) else (
    mklink /D "!target!" "%%D"
    echo   link  skills\!name!
  )
)

:: Agents (symlink each blender-blast-*.md file)
for %%F in ("%BB%\agents\blender-blast-*.md") do (
  set "name=%%~nxF"
  set "target=%GLOBAL%\agents\!name!"
  if exist "!target!" (
    echo   skip  agents\!name! (already exists)
  ) else (
    mklink "!target!" "%%F"
    echo   link  agents\!name!
  )
)

:: Rules
set "target=%GLOBAL%\rules\blender.md"
if exist "%target%" (
  echo   skip  rules\blender.md (already exists)
) else (
  mklink "%target%" "%BB%\rules\blender.md"
  echo   link  rules\blender.md
)

echo.
echo Done. Skills, agents, and rules are now available in every Claude Code session.
echo To uninstall, run: uninstall.bat

endlocal
