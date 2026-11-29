@echo off
:: ==============================================================
::  SET THE PILOT KEY
::
::  Run this ONCE before MAKE_SETUP_EXE.bat if you want the
::  installer to carry your AWS key, so a tester can press Full AI
::  review and have it work without setting up an account.
::
::  You do not need this. Without it the installer still builds and
::  the statutory review works perfectly; only the AI half asks the
::  tester for their own provider.
::
::  READ THIS BEFORE USING IT
::
::  A key inside the installer can be extracted by anyone who has
::  the installer. That is not a flaw in the packaging; it is what
::  packaging is. So:
::
::    * use a SEPARATE IAM user, Bedrock invoke only
::    * never your main AWS key
::    * delete that IAM user the day the pilot ends
::
::  A spend cap is enforced inside the product, per installation.
::  An AWS budget alert tells you after the money is gone; this
::  refuses the call.
:: ==============================================================
setlocal EnableDelayedExpansion
title ContractShield - set the pilot key
cd /d "%~dp0"

echo.
echo  ============================================================
echo    Pilot key
echo  ============================================================
echo.
echo    This puts an AWS key inside the installer so testers do not
echo    have to configure a provider.
echo.
echo    Use a SEPARATE IAM user with Bedrock access only, never
echo    your main key. Anyone with the installer can extract it.
echo.
echo    Press Ctrl+C now if you would rather not.
echo.

set /p KEYID=  AWS Access Key ID: 
if "!KEYID!"=="" goto :nokey

:: The secret is read with a prompt that does not echo. A key in a
:: console history or a screenshot has already leaked.
for /f "delims=" %%S in ('powershell -NoProfile -Command "$s=Read-Host -AsSecureString '  AWS Secret Access Key'; [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))"') do set "SECRET=%%S"
if "!SECRET!"=="" goto :nokey

set "REGION=us-east-1"
set /p REGION=  Region [us-east-1]: 
if "!REGION!"=="" set "REGION=us-east-1"

set "CAP=25"
set /p CAP=  Spend cap in US dollars per installation [25]: 
if "!CAP!"=="" set "CAP=25"

set "LABEL=Pilot"
set /p LABEL=  Label shown to the tester [Pilot]: 
if "!LABEL!"=="" set "LABEL=Pilot"

powershell -NoProfile -Command ^
  "$o=[ordered]@{aws_access_key_id='!KEYID!';aws_secret_access_key='!SECRET!';region='!REGION!';cap_usd=[double]'!CAP!';label='!LABEL!'};" ^
  "$o | ConvertTo-Json | Set-Content -Encoding UTF8 'pilot_credentials.json'"

if not exist "pilot_credentials.json" (
  echo.
  echo  [X] The file could not be written.
  goto :done
)

echo.
echo  [OK] pilot_credentials.json written.
echo.
echo       Cap: $!CAP! per installation, enforced inside the product.
echo.
echo       Now run MAKE_SETUP_EXE.bat. The key will be inside the
echo       installer.
echo.
echo       To build WITHOUT the key later, delete
echo       pilot_credentials.json from this folder.
echo.
goto :done

:nokey
echo.
echo  Nothing was written. The installer will build without a key.
echo.

:done
pause
exit /b 0
