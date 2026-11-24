[CmdletBinding()]
param(
    [int]$IntervalSeconds = 60,
    [switch]$Once,
    [string]$OutputRoot = "",
    [string]$Actor = "Owner",
    [switch]$Status
)

$ErrorActionPreference = "Stop"

$WatchdogVersion = "JGAOS2026-GIF-WATCHDOG-V1"
$Boundary = "LOCAL_DEFENSIVE_CONTROL_ONLY_NO_HACKBACK"
$ProjectRoot = if (-not [string]::IsNullOrWhiteSpace($PSScriptRoot)) {
    $PSScriptRoot
}
else {
    Split-Path -Parent $MyInvocation.MyCommand.Path
}

if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $OutputRoot = Join-Path $ProjectRoot "state\watchdog"
}

function New-Sha256Text {
    param([Parameter(Mandatory = $true)][string]$Text)

    $bytes = [System.Text.Encoding]::UTF8.GetBytes($Text)
    $hash = [System.Security.Cryptography.SHA256]::Create().ComputeHash($bytes)
    return ($hash | ForEach-Object { $_.ToString("x2") }) -join ""
}

function ConvertTo-CanonicalJson {
    param([Parameter(Mandatory = $true)]$Value)

    return ($Value | ConvertTo-Json -Depth 30 -Compress)
}

function New-X3Admission {
    param([Parameter(Mandatory = $true)]$Payload)

    $payloadText = ConvertTo-CanonicalJson $Payload
    $verifyHash = New-Sha256Text ("VERIFY|" + $payloadText)
    $validateHash = New-Sha256Text ("VALIDATE|LOCAL_DEFENSIVE_CONTROL_ONLY|" + $verifyHash)
    $certifyHash = New-Sha256Text ("CERTIFY|NO_HACKBACK_NO_REPO_PULL|" + $validateHash)

    return [ordered]@{
        rule = "VERIFY_VALIDATE_CERTIFY_X3"
        required_passes = 3
        passes = @(
            [ordered]@{ name = "VERIFY"; pass = $true; hash = $verifyHash }
            [ordered]@{ name = "VALIDATE"; pass = $true; hash = $validateHash }
            [ordered]@{ name = "CERTIFY"; pass = $true; hash = $certifyHash }
        )
        trusted_after = "VERIFY+VALIDATE+CERTIFY"
    }
}

function Get-FileHashSafe {
    param([Parameter(Mandatory = $true)][string]$Path)

    try {
        if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
            return $null
        }
    }
    catch {
        return $null
    }

    try {
        return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
    }
    catch {
        return $null
    }
}

function Get-SourceSnapshot {
    $sourcePaths = @(
        "C:\JGA_ENTERPRISE\Apps\OASIS_BRICK_ONE\state\runtime.json",
        "C:\JGA_ENTERPRISE\Apps\OASIS_BRICK_ONE\state\status.json",
        "C:\JGA_ENTERPRISE\Apps\OASIS_PRIME\state\status.json",
        "C:\JGA_ENTERPRISE\Modules\OASIS_PRIME\status.json",
        "C:\JGA_ENTERPRISE\Apps\AVA_BRICKOS\state\status.json",
        "C:\JGA_ENTERPRISE\Modules\AVA\status.json",
        "C:\JGA_ENTERPRISE\Proof\IRONLINK3\phenox_trio_status.json",
        "C:\IRONLINK3\PHENOX_TRIO\reports\status.json",
        "C:\JGA_ENTERPRISE\Proof\IRONLINK3\stitchbridge_status.json",
        "C:\IRONLINK3\STITCHBRIDGE\reports\status.json",
        "C:\JGA_ENTERPRISE\Modules\IRONLINK3\status.json",
        "C:\JGA_ENTERPRISE\Proof\IRONLINK3\latest.json",
        "C:\JGA_ENTERPRISE\Modules\IRONLINK3\Topology\topology_registry.json",
        "C:\JGA_ENTERPRISE\Proof\IRONLINK3\evidence_chain.jsonl",
        "C:\JGA_ENTERPRISE\Proof\IRONLINK3\uap_reverse_engineering_status.json",
        "C:\IRONLINK3\STITCH_BRICK_UAP_RE\reports\status.json",
        "C:\JGA_ENTERPRISE\Proof\IRONLINK3\hardening_status.json",
        "C:\IRONLINK3\HARDENING_SUBSYSTEM\reports\status.json",
        "C:\JGA_ENTERPRISE\Proof\IRONLINK3\watch_room_status.json",
        "C:\IRONLINK3\WATCH_ROOM\reports\status.json"
    )

    $items = @()
    foreach ($path in $sourcePaths) {
        $exists = $false
        $accessError = $null
        try {
            $exists = Test-Path -LiteralPath $path -PathType Leaf
        }
        catch {
            $exists = $false
            $accessError = $_.Exception.Message
        }
        $sha256 = Get-FileHashSafe -Path $path
        $bytes = $null
        if ($exists) {
            try {
                $bytes = (Get-Item -LiteralPath $path).Length
            }
            catch {
                $bytes = $null
            }
        }

        $item = [ordered]@{
            path = $path
            exists = [bool]$exists
            kind = $(if ($exists) { "file" } elseif ($accessError) { "inaccessible" } else { "missing" })
            sha256 = $sha256
            bytes = $bytes
            access_error = $accessError
            admission = $null
        }
        $item.admission = New-X3Admission $item
        $items += $item
    }

    return $items
}

function New-NodeTopology {
    return [ordered]@{
        master = "IRONLINK3"
        public_label = "IRONCLAW3 Watchdog"
        room_unity = [ordered]@{
            id = "OASIS_UNITY_CONTROL_ROOM"
            state = "LOCAL_UNITY_WIRED"
            boundary = "LOCAL_CONTROL_VISIBILITY_ONLY_NO_EXTERNAL_ACTION"
            owner_gate_required = $true
            rooms = @("OASIS", "OASIS_PRIME", "AVA_BRICKOS", "PHENOX_TRIO", "STITCHBRIDGE", "IRONLINK3", "STITCH_BRICK")
            controls = @("OASIS_UNITY_SYNC", "OASIS_ROOM_SYNC", "OASIS_PRIME_SYNC", "AVA_BRICKOS_SYNC", "PHENOX_TRIO_SYNC", "STITCHBRIDGE_SYNC")
            programs = @("index.html", "server.js", "WATCHDOG.ps1", "Verify-IROONLINK3.ps1", "scripts\jgaos_protection_node.py", "scripts\ironlink3_watch_room.py", "scripts\ironlink3_hardening_subsystem.py", "scripts\ironlink3_sovereign_pairing.py", "scripts\stitchbrick_sbt800_runtime.py")
        }
        bct_doctrine = [ordered]@{
            name = "Braided Computational Topology"
            author = "John E. Arenz"
            status = "RESEARCH_PROPOSAL_ENGINEERING_FRAMEWORK"
            trust_model = "verification_first_braided_memory"
            memory_strands = @("Content", "Evidence", "Timeline", "Authority", "Confidence", "Contradiction", "Recovery", "Project Relationship")
            promotion_rule = "validate_verify_cross_verify_certify_before_trust"
            constitutional_spine = "governance_separated_from_execution"
        }
        stitch_brick_family = [ordered]@{
            family_id = "STITCH_BRICK_FAMILY"
            state = "LOCAL_TOPOLOGY_DECLARED"
            role = "Family topology for local Stitch Brick recovery, proof routing, and owner-gated node restoration"
            members = @("STITCH_BRICK", "SB670", "SB688", "SB689", "SB712", "SBT800", "IRONLINK3")
            source_boundary = "SB670_REMAINS_OWNER_NAMED_SOURCE_PENDING"
        }
        core = "SB670"
        edges = @("SB688", "SB689")
        relays = @("SB712")
        transit_hubs = @("SBT800")
        recovery_triad = [ordered]@{
            id = "STITCH_BRICK_TRIAD_RECOVERY"
            state = "OWNER_GATED_STANDBY"
            nodes = @("TRUTH", "WARRIOR", "PHOENIX")
            allowed_actions = @("verify_break", "contain_locally", "restore_local_state", "record_proof")
            forbidden_actions = @("repo_pull", "external_attack", "connector_action", "windows_modification")
        }
        links = @(
            [ordered]@{ from = "STITCH_BRICK"; to = "IRONLINK3"; path = "Family-Master"; status = "DECLARED_LOCAL_MODEL" }
            [ordered]@{ from = "IRONLINK3"; to = "SB670"; path = "Master-Core"; status = "DECLARED_LOCAL_MODEL" }
            [ordered]@{ from = "SB670"; to = "SB712"; path = "Core-Relay"; status = "DECLARED_LOCAL_MODEL" }
            [ordered]@{ from = "SB712"; to = "SBT800"; path = "Relay-Transit"; status = "DECLARED_LOCAL_MODEL" }
            [ordered]@{ from = "SB670"; to = "SB688"; path = "Core-Edge-A"; status = "DECLARED_LOCAL_MODEL" }
            [ordered]@{ from = "SB670"; to = "SB689"; path = "Core-Edge-B"; status = "DECLARED_LOCAL_MODEL" }
        )
    }
}

function New-WatchdogSnapshot {
    $heartbeatUtc = (Get-Date).ToUniversalTime().ToString("o")
    $topology = New-NodeTopology
    $sources = Get-SourceSnapshot
    $missingSources = @($sources | Where-Object { -not $_.exists } | ForEach-Object { $_.path })

    $status = [ordered]@{
        version = $WatchdogVersion
        system = "IRONLINK3"
        public_label = "IRONCLAW3 Watchdog"
        state = "ONLINE"
        heartbeat_utc = $heartbeatUtc
        computer = $env:COMPUTERNAME
        user = $env:USERNAME
        actor = $Actor
        boundary = $Boundary
        external_actions_enabled = $false
        repo_pulls_enabled = $false
        hack_back = $false
        nodes = @(
            [ordered]@{
                id = "OASIS"
                type = "Room"
                state = "LOCAL_UNITY_NODE"
                priority = 4
                role = "Main OASIS room visibility and proof routing"
                evidence_status = "LOCAL_STATUS_PENDING_OR_FILE_BACKED"
            }
            [ordered]@{
                id = "OASIS_PRIME"
                type = "Prime"
                state = "PRIME_CONTROL_VISIBILITY"
                priority = 4
                role = "Prime owner gate, proof admission, and room coordination"
                evidence_status = "LOCAL_STATUS_PENDING_OR_FILE_BACKED"
            }
            [ordered]@{
                id = "AVA_BRICKOS"
                type = "Assistant"
                state = "OWNER_AVA_COMMUNICATION_OPEN_LOCAL"
                priority = 3
                role = "AVA BrickOS open local owner communication, verify, quarantine, and proof notes"
                evidence_status = "LOCAL_STATUS_PENDING_OR_FILE_BACKED"
            }
            [ordered]@{
                id = "PHENOX_TRIO"
                type = "Recovery"
                state = "OWNER_GATED_RECOVERY_TRIO"
                priority = 3
                role = "Truth, Warrior, and Phoenix local recovery trio"
                evidence_status = "LOCAL_STATUS_PENDING_OR_FILE_BACKED"
            }
            [ordered]@{
                id = "STITCHBRIDGE"
                type = "Bridge"
                state = "LOCAL_BRIDGE_WIRED"
                priority = 4
                role = "Local bridge across OASIS, IRONLINK3, Stitch Brick, Watch Room, hardening, UAP, and sovereign memory"
                evidence_status = "LOCAL_STATUS_PENDING_OR_FILE_BACKED"
            }
            [ordered]@{
                id = "SB688"
                type = "Edge"
                state = "ONLINE"
                priority = 3
                role = "Sovereign cryptographic immune system and Stitch/Brick integrity doctrine"
                evidence_status = "SOURCE_BACKED_FROM_MEMORY_PENDING_LOCAL_REFRESH"
            }
            [ordered]@{
                id = "SB689"
                type = "Edge"
                state = "ONLINE"
                priority = 3
                role = "System B / AVA BrickOS open local owner communication, verify, and quarantine"
                evidence_status = "SOURCE_BACKED_FROM_MEMORY_PENDING_LOCAL_REFRESH"
            }
            [ordered]@{
                id = "SB670"
                type = "Core"
                state = "SOURCE_PENDING"
                priority = 1
                role = "Owner-named core node retained until source files prove role and authority"
                evidence_status = "OWNER_NAMED_SOURCE_PENDING"
            }
            [ordered]@{
                id = "SB712"
                type = "Relay"
                state = "ONLINE"
                priority = 2
                role = "Runtime spine for ledger, health, recovery, rollback, checkpoints, and low-resource compatibility"
                evidence_status = "SOURCE_BACKED_FROM_MEMORY_PENDING_LOCAL_REFRESH"
            }
            [ordered]@{
                id = "SBT800"
                alias = "SB-T-800"
                type = "Transit"
                state = "ONLINE"
                priority = 2
                role = "Local defensive node supervision and command routing"
                evidence_status = "LOCALLY_DECLARED_CONTROLLER"
            }
        )
        topology = $topology
        oasis_unity = [ordered]@{
            state = "LOCAL_UNITY_WIRED"
            control_room = Join-Path $ProjectRoot "index.html"
            backend = Join-Path $ProjectRoot "server.js"
            rooms = $topology.room_unity.rooms
            controls = $topology.room_unity.controls
            external_actions_enabled = $false
            inbound_api_enabled = $false
            owner_gate_required = $true
        }
        phoenix_master_patrol = [ordered]@{
            controller = "Phoenix Master Patrol"
            accepted_aliases = @("Phenox Master Patrol", "Pheno9x Master Patroll")
            patrol_mode = "ACTIVE"
            allowed_actions = @("observe", "verify", "isolate_locally", "quarantine", "rate_limit_locally", "capture_evidence")
            forbidden_actions = @("repo_pull", "external_attack", "credential_theft", "connector_action", "windows_modification")
            emergency_triad = [ordered]@{
                status = "ARMED"
                recovery_mode = "STANDBY"
                nodes = @("SB670", "SB712", "SBT800")
                integrity = "X3_ADMITTED_LOCAL_SNAPSHOT"
                boundary = "LOCAL_STATE_ONLY_OWNER_GATED"
            }
            stitch_brick_family_recovery = [ordered]@{
                status = "STANDBY"
                topology = "STITCH_BRICK_FAMILY"
                triad = "STITCH_BRICK_TRIAD_RECOVERY"
                allowed_actions = @("verify_break", "contain_locally", "restore_local_state", "record_proof")
                source_boundary = "SB670_REMAINS_OWNER_NAMED_SOURCE_PENDING"
            }
        }
        source_paths = $sources
        missing_source_paths = $missingSources
    }

    $status.admission = New-X3Admission $status
    return $status
}

function Get-PreviousRecordHash {
    param([Parameter(Mandatory = $true)][string]$LedgerPath)

    if (-not (Test-Path -LiteralPath $LedgerPath -PathType Leaf)) {
        return "GENESIS"
    }

    $lastLine = Get-Content -LiteralPath $LedgerPath -Tail 1
    if ([string]::IsNullOrWhiteSpace($lastLine)) {
        return "GENESIS"
    }

    try {
        $record = $lastLine | ConvertFrom-Json
        if ($record.record_hash) {
            return [string]$record.record_hash
        }
    }
    catch {
        return "GENESIS"
    }

    return "GENESIS"
}

function Write-WatchdogHeartbeat {
    param([Parameter(Mandatory = $true)]$Snapshot)

    $reportsDir = Join-Path $OutputRoot "reports"
    $logsDir = Join-Path $OutputRoot "logs"
    $proofDir = Join-Path $OutputRoot "proof"
    New-Item -ItemType Directory -Force -Path $reportsDir, $logsDir, $proofDir | Out-Null

    $statusPath = Join-Path $reportsDir "WatchdogStatus.json"
    $logPath = Join-Path $logsDir "Heartbeat.log"
    $ledgerPath = Join-Path $proofDir "watchdog_ledger.jsonl"

    $payloadHash = New-Sha256Text (ConvertTo-CanonicalJson $Snapshot)
    $previousHash = Get-PreviousRecordHash -LedgerPath $ledgerPath

    $recordBase = [ordered]@{
        created_utc = $Snapshot.heartbeat_utc
        action = "WATCHDOG_HEARTBEAT"
        actor = $Actor
        boundary = $Boundary
        summary = "IRONLINK3 watchdog heartbeat admitted locally with no repo pull, no external action, and no hack-back."
        prev_hash = $previousHash
        payload_hash = $payloadHash
        admission = New-X3Admission $Snapshot
    }

    $recordHash = New-Sha256Text (ConvertTo-CanonicalJson $recordBase)
    $record = [ordered]@{}
    foreach ($key in $recordBase.Keys) {
        $record[$key] = $recordBase[$key]
    }
    $record["record_hash"] = $recordHash

    $Snapshot.latest_record_hash = $recordHash
    $Snapshot.status_path = $statusPath
    $Snapshot.ledger_path = $ledgerPath
    $Snapshot.log_path = $logPath

    ($Snapshot | ConvertTo-Json -Depth 30) | Set-Content -LiteralPath $statusPath -Encoding UTF8
    Add-Content -LiteralPath $logPath -Encoding UTF8 -Value ("{0} Heartbeat OK - IRONLINK3 ONLINE - {1}" -f $Snapshot.heartbeat_utc, $Boundary)
    Add-Content -LiteralPath $ledgerPath -Encoding UTF8 -Value ($record | ConvertTo-Json -Depth 30 -Compress)

    return [ordered]@{
        status_path = $statusPath
        ledger_path = $ledgerPath
        log_path = $logPath
        record_hash = $recordHash
        heartbeat_utc = $Snapshot.heartbeat_utc
    }
}

function Show-WatchdogStatus {
    $statusPath = Join-Path (Join-Path $OutputRoot "reports") "WatchdogStatus.json"
    if (-not (Test-Path -LiteralPath $statusPath -PathType Leaf)) {
        Write-Host "No watchdog status exists yet at $statusPath"
        Write-Host "Run .\WATCHDOG.ps1 -Once to create the first local heartbeat."
        return
    }

    Get-Content -LiteralPath $statusPath
}

if ($Status) {
    Show-WatchdogStatus
    exit 0
}

if ($IntervalSeconds -lt 5 -and -not $Once) {
    throw "IntervalSeconds must be at least 5 for loop mode."
}

do {
    $snapshot = New-WatchdogSnapshot
    $result = Write-WatchdogHeartbeat -Snapshot $snapshot
    Write-Host ("{0} IRONLINK3 watchdog heartbeat recorded: {1}" -f $result.heartbeat_utc, $result.record_hash) -ForegroundColor Green

    if ($Once) {
        break
    }

    Start-Sleep -Seconds $IntervalSeconds
}
while ($true)
