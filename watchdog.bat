@echo off
REM FinAgent Watchdog - keeps the web server alive 24/7
REM Cold-start (launch when port down) + crash-restart + freeze/hang detection
REM + single-instance heartbeat lock.
REM NOTE: keep this file pure ASCII. cmd.exe reads .bat in the GBK code page,
REM       and UTF-8 Chinese comments here corrupt batch parsing.
REM Self-hide: when launched visibly by Task Scheduler (no arg), re-launch
REM hidden via VBS and exit, so the keep-alive never flashes a window.
if not "%~1"=="__hidden__" (
    wscript.exe "%~dp0watchdog_hidden.vbs"
    exit /b 0
)
cd /d C:/Users/<USER>\finagent
set PYTHON=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\python.exe
REM Agent shadow flags (2026-11-29; user-authorized; remove to disable)
set AGENT_LEDGER_ENABLED=1
set AGENT_GATEWAY_ENABLED=1
set AGENT_SHADOW_MODE=1
set LOCK=C:/Users/<USER>\finagent\.watchdog.lock
set LOG=C:/Users/<USER>\finagent\watchdog.log
set PROBE=C:/Users/<USER>\finagent\scripts\watchdog_probe.py
set CTL=C:/Users/<USER>\finagent\scripts\watchdog_ctl.py
set DUMPER=C:/Users/<USER>\finagent\scripts\watchdog_pyspy_dump.py
REM ASCII ONLY -- see the NOTE at the top of this file. Non-ASCII here corrupts parsing.
REM 2026-09-21: capture the freeze scene with py-spy (reads memory; needs no cooperation
REM   from the target). 0.4.2 verified present on this machine.
REM   Path is hardcoded, same style as PYTHON above.
REM   If py-spy is absent, the `if exist` below skips it silently AND the restart still
REM   happens -- restart takes priority over forensics.
set PYSPY=C:/Users/<USER>\AppData\Local\Programs\Python\Python311\Scripts\py-spy.exe
set STACKLOG=C:/Users/<USER>\finagent\logs\watchdog_stacks.log

REM Single-instance guard: exit if another live watchdog (heartbeat < 180s) exists
for /f "delims=" %%A in ('powershell -NoProfile -Command "if (Test-Path '%LOCK%') { [int]((Get-Date) - (Get-Item '%LOCK%').LastWriteTime).TotalSeconds } else { 9999 }"') do set _AGE=%%A
if defined _AGE (
    if not "%_AGE%"=="9999" (
        if %_AGE% LSS 180 exit /b 0
    )
)

:loop
REM Refresh heartbeat
echo heartbeat> "%LOCK%"
REM Check if port 8888 is listening
netstat -ano | findstr ":8888.*LISTENING" >nul
if %errorlevel% neq 0 goto down

REM Port up: probe daemon liveness. exit 0=ok 1=frozen 2=hang 13=post_market.
REM   EXACT match, and the code is 13, ON PURPOSE: cmd.exe itself returns 3
REM   for "path not found" and 9009 for "command not found" (both measured),
REM   so a code of 3 would make a MISSING INTERPRETER look like the post-market
REM   window and the watchdog would silently stop restarting. Keep it exact:
REM   `if errorlevel 13` means rc >= 13, which 9009 would also satisfy.
REM   It must also stay the FIRST test -- `if errorlevel 2` would match 13.
"%PYTHON%" "%PROBE%"
if "%errorlevel%"=="13" goto post_market_skip
if errorlevel 2 goto hang
if errorlevel 1 goto frozen
goto wait

:down
REM Port 8888 is not listening -- but a transient netstat miss can happen while the
REM   server is UP and running the post-market pipeline (3 of the 4 measured in-window
REM   restarts were "Server DOWN"). THIS path is netstat-driven, so it does NOT pass
REM   the probe: ask liveness here. If the post-market window is active, skip this
REM   tick -- a kill+restart would collide with the pipeline writing to the DB
REM   (database is locked). If the server is really down the probe cannot answer;
REM   :post_market_guard then returns 1 and we restart as before (fail open).
call :post_market_guard
if not errorlevel 1 goto post_market_skip
echo [%date% %time:~0,5%] Server DOWN - restarting...
echo [%date% %time:~0,5%] Server DOWN - restarting...>> "%LOG%"
call :prestart
start /min "" "%PYTHON%" -m src.web_server
call :pace 10
goto wait

:frozen
REM Belt-and-braces (accounting 77): the rc=13 test above already keeps this
REM   path out of the post-market window; this guard survives a later edit of
REM   that mapping. Same at :hang. Ask liveness BEFORE killing anything.
call :post_market_guard
if not errorlevel 1 goto post_market_skip
echo [%date% %time:~0,5%] Daemon FROZEN (stale last_tick) - killing and restarting web_server...
echo [%date% %time:~0,5%] Daemon FROZEN (stale last_tick) - killing and restarting web_server...>> "%LOG%"
goto killrestart

:hang
REM Belt-and-braces (accounting 77) -- see :frozen above. NOTE: a probe that
REM   cannot reach the server also returns 1 here, which fails OPEN to restart.
call :post_market_guard
if not errorlevel 1 goto post_market_skip
echo [%date% %time:~0,5%] Web server HUNG (liveness timeout) - killing and restarting...
echo [%date% %time:~0,5%] Web server HUNG (liveness timeout) - killing and restarting...>> "%LOG%"
goto killrestart

:killrestart
REM Budget FIRST, then kill-listeners, then start (docs/fix-plan-guardian.md section 3):
REM on TRIP we exit WITHOUT killing -- a degraded but running server beats none.
call :prestart
REM ASCII ONLY -- see the NOTE at the top of this file. Non-ASCII here corrupts parsing.
REM 2026-09-21: capture the stack BEFORE killing. Why: on 09-21 the daemon froze 10 times
REM   in one day, and this script only said "killing and restarting" -- no stack, no record
REM   of what it was doing, so a whole day of chasing produced only guesses. The project's
REM   own gate (scripts/defect_claim_gate.py:256) already says: to claim a process is
REM   frozen/stuck, you MUST run py-spy first. So let the one component that KNOWS it is
REM   frozen be the one that runs it.
REM   NOTE: the dump runs inside the for loop (the PID comes from netstat). Do NOT use
REM   %time% here -- a for block expands variables at parse time and would print a stale
REM   value without delayedexpansion. The time anchor is watchdog.log's own timestamp,
REM   correlated by append order.
for /f "tokens=5" %%P in ('netstat -ano ^| findstr ":8888.*LISTENING"') do (
    echo ---------------- >> "%STACKLOG%"
    REM py-spy runs under a REAL timeout (scripts/watchdog_pyspy_dump.py, backlog 199):
    REM   --nonblocking is NOT a give-up bound, so a blocking dump would stall the
    REM   heartbeat loop and a 2nd watchdog would spawn. The helper bounds it.
    if exist "%PYSPY%" call "%PYTHON%" -X utf8 "%DUMPER%" %%P "%STACKLOG%"
    taskkill /F /PID %%P >nul 2>&1
)
call :pace 3
start /min "" "%PYTHON%" -m src.web_server
call :pace 10
goto wait

:post_market_skip
REM The post-market pipeline is running and writing to the DB -- do NOT
REM   kill+restart now. Re-check next tick; the heartbeat keeps refreshing here,
REM   so no sibling watchdog will spawn.
echo [%date% %time:~0,5%] post_market active - skipping restart this tick
echo [%date% %time:~0,5%] post_market active - skipping restart this tick>> "%LOG%"
goto wait

:wait
call :pace 60
goto loop

REM ======== A7 #72: paced tick + restart budget (scripts/watchdog_ctl.py) ========
REM NOTE: the three stop handlers below use `exit 1`, NOT `exit /b 1`. They are
REM   reached from inside the call frames of :prestart / :pace, and `exit /b` only
REM   pops the call frame -- the caller then falls through to `goto loop` and the
REM   hot loop comes straight back. Measured in the harness: with `exit /b 1` the
REM   pace-failure branch printed for the whole 15s bound instead of stopping.
REM Why: `timeout.exe /t N /nobreak` returns rc=1 IMMEDIATELY when it has no console
REM   input handle, and the caller CANNOT tell that apart from a real sleep. A dead tick
REM   therefore degenerates into a hot restart loop -- and a hot restart is exactly the
REM   ammunition for #76 (two web_server instances => duplicate orders). The persistent
REM   defect is that restarts had NO budget at all; watchdog_ctl.py is that budget, and
REM   until now nothing called it.
REM :pace N   sleeps N seconds and MEASURES the sleep. rc=1 => it did not really sleep
REM           (<80%) => stop the watchdog instead of spinning. A tick that merely "looks
REM           slept" is the one failure we cannot see from the caller side.
REM :prestart asks the restart budget before every start. Verdicts (exactly one
REM           machine-readable stdout line; thresholds live in watchdog_ctl.py, not here):
REM             ALLOW         -> start now
REM             BACKOFF <sec> -> sleep <sec> (measured), then start
REM             TRIP          -> exit; a human runs `watchdog_ctl.py reset`
REM           Unreadable or empty output falls through to :budgetfail (fail CLOSED): an
REM           unparseable budget must never silently degrade into "no budget".

:prestart
set "_DEC="
set "_BSEC="
REM NOTE: the command string below MUST start with a token that is not a quote.
REM   `for /f ... in ('"prog" args')` makes cmd strip the outer quotes and then choke
REM   ("The filename, directory name, or volume label syntax is incorrect"), so the
REM   budget line never arrives and EVERY restart would hit :budgetfail. Measured in
REM   the harness. Leaving %PYTHON% unquoted also works but breaks if the path ever
REM   contains a space (measured). `call "prog" args` is the form that survives both.
for /f "tokens=1,2" %%A in ('call "%PYTHON%" -X utf8 "%CTL%" budget') do (
    set "_DEC=%%A"
    set "_BSEC=%%B"
)
if "%_DEC%"=="ALLOW" goto :eof
if "%_DEC%"=="BACKOFF" goto budget_backoff
if "%_DEC%"=="TRIP" goto trip
goto budgetfail

:budget_backoff
REM Seconds come from watchdog_ctl's BACKOFF_LADDER -- do not hardcode 30/60 in here.
call :pace %_BSEC%
goto :eof

:post_market_guard
REM Ask /api/liveness whether the post-market window is active.
REM   rc 0 = active (caller must SKIP the restart), 1 = not/unknown (proceed).
REM   "unknown" fails OPEN toward restart -- a down server must be restarted.
REM   NOTE: a DIFFERENT exit-code domain from the probe's 0/1/2/13.
"%PYTHON%" -X utf8 "%PROBE%" --post-market
if errorlevel 1 exit /b 1
exit /b 0

:pace
"%PYTHON%" -X utf8 "%CTL%" pace %1
if errorlevel 1 goto pacefail
goto :eof

:trip
echo [%date% %time:~0,5%] Watchdog restart budget TRIP - exiting, human review needed
echo [%date% %time:~0,5%] Watchdog restart budget TRIP - exiting, human review needed>> "%LOG%"
echo [%date% %time:~0,5%] To recover: watchdog_ctl.py reset>> "%LOG%"
exit 1

:pacefail
echo [%date% %time:~0,5%] Watchdog pace FAILED - tick did not really sleep, exiting to avoid hot-loop
echo [%date% %time:~0,5%] Watchdog pace FAILED - tick did not really sleep, exiting to avoid hot-loop>> "%LOG%"
exit 1

:budgetfail
echo [%date% %time:~0,5%] Watchdog budget unreadable - refusing to restart (fail closed)
echo [%date% %time:~0,5%] Watchdog budget unreadable - refusing to restart (fail closed)>> "%LOG%"
exit 1
