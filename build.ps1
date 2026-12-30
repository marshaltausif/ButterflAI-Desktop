$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot ButterflAI)
npm ci --ignore-scripts --no-audit --no-fund
if($LASTEXITCODE){throw 'Dependency setup failed'}
python bundle.py
if($LASTEXITCODE){throw 'Bundle failed'}
python pack10.py
if($LASTEXITCODE){throw 'Packaging failed'}
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /platform:x64 /win32icon:ButterflAI.ico /resource:client10.zip,app /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /out:..\ButterflAI-Setup.exe setup10.g.cs
if($LASTEXITCODE){throw 'Installer build failed'}
