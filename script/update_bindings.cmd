@echo off
rem Automates the steps from switching to the 'update' branch up to regenerating lib/.
rem Examples check, git commit and git push are intentionally left to the user.
rem
rem Usage: script\update_bindings.cmd [--dry-run] [--skip-switch] [--smoke] [--branch NAME]
rem   --dry-run      Print the commands without executing them
rem   --skip-switch  Do not run 'git switch'
rem   --smoke        Run script\examples_smoke_test.rb after generation
rem   --branch NAME  Branch to switch to (default: update)

setlocal EnableExtensions
rem %0 is shifted away by 'shift', so keep the script directory first
set "SCRIPT_DIR=%~dp0"
set "BRANCH=update"
set "DRYRUN="
set "SKIPSWITCH="
set "SMOKE="

:parse_args
if "%~1"=="" goto args_done
if /i "%~1"=="--dry-run" (set "DRYRUN=1" & shift & goto parse_args)
if /i "%~1"=="--skip-switch" (set "SKIPSWITCH=1" & shift & goto parse_args)
if /i "%~1"=="--smoke" (set "SMOKE=1" & shift & goto parse_args)
if /i "%~1"=="--branch" (set "BRANCH=%~2" & shift & shift & goto parse_args)
echo Unknown option: %~1
exit /b 2
:args_done

pushd "%SCRIPT_DIR%.." || exit /b 1

if not defined DRYRUN (
    for %%c in (git python ruby cc rm) do (
        where %%c >nul 2>&1 || (echo [ERROR] '%%c' was not found in PATH. & goto fail)
    )
)

if not defined SKIPSWITCH (
    echo.
    echo [1/6] Switching to branch %BRANCH%
    call :run git switch %BRANCH% || goto fail
)

echo.
echo [2/6] Updating submodules (raylib, raygui, physac)
call :run git submodule update --init --remote raylib_dll/raylib raygui_dll/raygui physac_dll/physac || goto fail

rem generate_api_schema.cmd ends with 'rm', so its exit code is meaningless; the tool check above covers the likely failures.
echo.
echo [3/6] Generating API schemas
cd script
call :run call generate_api_schema.cmd
if exist rlparser.exe del rlparser.exe
cd ..

echo.
echo [4/6] Generating raw mapping tables and refining them (generator\refine_mapping.py)
cd generator
call :run call generate_initial_mapping.cmd || goto fail
cd ..

echo.
echo [5/6] Generating lib\*.rb
cd generator
call :run call batch_generate.cmd
cd ..

echo.
echo [6/6] Checking syntax of lib\*.rb
if not defined DRYRUN (
    set "SYNTAX_FAILED="
    for %%f in (lib\*.rb) do ruby -c %%f >nul || (echo [ERROR] Syntax error in %%f & set "SYNTAX_FAILED=1")
    if defined SYNTAX_FAILED goto fail
)

if defined SMOKE (
    echo.
    echo [extra] Running examples smoke test
    call :run ruby script\examples_smoke_test.rb || goto fail
)

echo.
echo ===== Changes =====
call :run git --no-pager status --short -- lib generator raylib_dll raygui_dll physac_dll
echo.
echo Done. Next steps (manual): run some examples, then commit and push:
echo   git add -A ^&^& git commit ^&^& git push origin %BRANCH%
popd
exit /b 0

:fail
echo.
echo Aborted.
popd
exit /b 1

rem :run command...
:run
if defined DRYRUN (
    echo [dry-run] %*
    exit /b 0
)
%*
exit /b %ERRORLEVEL%
