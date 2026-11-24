[CmdletBinding()]
param(
    [int]$Port = 3000
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ProjectRoot

$addresses = Get-NetIPAddress -AddressFamily IPv4 -PrefixOrigin Dhcp -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -notlike "169.254.*" -and $_.IPAddress -ne "127.0.0.1" } |
    Select-Object -ExpandProperty IPAddress

Write-Host "OASIS Universal Braid VR world" -ForegroundColor Cyan
Write-Host "Same computer: http://127.0.0.1:$Port/vr.html" -ForegroundColor Green
foreach ($address in $addresses) {
    Write-Host "Headset on local network: http://${address}:$Port/vr.html" -ForegroundColor Green
}
Write-Host "For immersive WebXR on another device, use an HTTPS reverse proxy or hosted HTTPS URL." -ForegroundColor Yellow
Write-Host ""

$env:PORT = $Port
npm start