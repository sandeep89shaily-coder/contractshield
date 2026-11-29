@echo off
:: ==============================================================
::  WHERE DOES THE CONTRACT TEXT GO?
::
::  Asks your own AWS account which Anthropic inference profiles it
::  can use, and whether any of them keep processing inside Canada.
::
::  This matters more than it looks. A request can enter AWS at
::  ca-central-1 and still be inferred in Virginia, because the
::  model identifier carries the routing:
::
::     us.anthropic....     runs in the United States
::     ca.anthropic....     runs in Canada
::     global.anthropic...  runs anywhere
::
::  The prefix is the whole answer, and it is invisible unless you
::  look for it.
:: ==============================================================
setlocal EnableDelayedExpansion
title ContractShield - where does the text go
cd /d "%~dp0"

echo.
echo  ============================================================
echo    Checking what your AWS account can do
echo  ============================================================
echo.

python -c "import data_residency as d; r=d.discover_profiles(); print('  ERROR:', r['error']) if not r['ok'] else None; print('  CANADA-ROUTED PROFILES:'); [print('     ', p) for p in r['canada']] or print('      (none)'); print(); print('  CROSS-BORDER PROFILES:'); [print('     ', p) for p in r['cross_border'][:8]] or print('      (none)')"

echo.
echo  ------------------------------------------------------------
echo.
echo    If a ca. profile is listed above, Canadian residency is
echo    available on this account. Put that identifier in the
echo    Bedrock model field in Settings and the claim becomes true.
echo.
echo    If none is listed, contract text is processed outside
echo    Canada. That is lawful and ordinary, but it is cross-border
echo    processing and your client should be told.
echo.
pause
exit /b 0
