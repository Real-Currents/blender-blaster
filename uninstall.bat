@echo off
:: Remove blender-blaster symlinks from %USERPROFILE%\.claude

setlocal EnableDelayedExpansion

set "GLOBAL=%USERPROFILE%\.claude"

echo Removing blender-blaster symlinks from %GLOBAL%

for /d %%D in ("%GLOBAL%\skills\blender-blast-*") do (
  rmdir "%%D"
  echo   removed skills\%%~nxD
)

for %%F in ("%GLOBAL%\agents\blender-blast-*.md") do (
  del "%%F"
  echo   removed agents\%%~nxF
)

if exist "%GLOBAL%\rules\blender.md" (
  del "%GLOBAL%\rules\blender.md"
  echo   removed rules\blender.md
)

echo Done.

endlocal
