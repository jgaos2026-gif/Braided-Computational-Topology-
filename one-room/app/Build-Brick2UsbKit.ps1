param(
    [string]$OutputRoot = (Join-Path $PSScriptRoot "output\BRICK2_DATA_INTEGRITY_USB_KIT")
)

$ErrorActionPreference = "Stop"
$sourceRoot = $PSScriptRoot
$resolvedOutput = [System.IO.Path]::GetFullPath($OutputRoot)
$sourceItems = @(
    "brick2.html",
    "scripts\brick2.js",
    "styles\brick2.css",
    "docs\BRICK2_DATA_INTEGRITY_LEASE_KIT.md"
)

New-Item -ItemType Directory -Path $resolvedOutput -Force | Out-Null

foreach ($item in $sourceItems) {
    $sourcePath = Join-Path $sourceRoot $item
    if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) {
        throw "Missing Brick 2 lease kit source: $item"
    }
    $targetPath = Join-Path $resolvedOutput $item
    New-Item -ItemType Directory -Path (Split-Path -Parent $targetPath) -Force | Out-Null
    Copy-Item -LiteralPath $sourcePath -Destination $targetPath -Force
}

$manifest = [ordered]@{
    id = "BRICK2_DATA_INTEGRITY_USB_KIT"
    createdAt = (Get-Date).ToUniversalTime().ToString("o")
    boundary = "LOCAL_BRICK2_DATA_INTEGRITY_OWNER_GATED_NO_AUTOMATIC_CALLS_PAYMENTS_OR_DELIVERY"
    leaseBoundary = "REQUEST_ONLY_OWNER_APPROVAL_REQUIRED_NO_AUTOMATIC_LEASE_CHARGE_DELIVERY_OR_CALLING"
    externalActionsEnabled = $false
    automaticCallsEnabled = $false
    automaticLeaseChargeEnabled = $false
    automaticDeliveryEnabled = $false
    files = @()
}

foreach ($item in $sourceItems) {
    $targetPath = Join-Path $resolvedOutput $item
    $hash = Get-FileHash -LiteralPath $targetPath -Algorithm SHA256
    $manifest.files += [ordered]@{
        path = $item.Replace("\", "/")
        sha256 = $hash.Hash.ToLowerInvariant()
        bytes = (Get-Item -LiteralPath $targetPath).Length
    }
}

$manifestPath = Join-Path $resolvedOutput "BRICK2_USB_MANIFEST.json"
$manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $manifestPath -Encoding UTF8

Write-Host "Brick 2 Data Integrity lease kit built:" -ForegroundColor Green
Write-Host $resolvedOutput
Write-Host "Owner approval is still required before calls, charges, delivery, or collection of private business records." -ForegroundColor Yellow
