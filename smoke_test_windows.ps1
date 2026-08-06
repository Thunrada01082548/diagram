param(
    [string]$BaseUrl = "http://localhost:8000",
    [int]$TimeoutSeconds = 240
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$OutputDir = Join-Path $ProjectRoot "test_outputs"
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

function Invoke-JsonPost {
    param(
        [Parameter(Mandatory = $true)][string]$Uri,
        [Parameter(Mandatory = $true)][object]$Payload
    )

    $json = $Payload | ConvertTo-Json -Depth 50 -Compress
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    return Invoke-RestMethod `
        -Uri $Uri `
        -Method Post `
        -ContentType "application/json; charset=utf-8" `
        -Body $bytes
}

function Wait-DiagramJob {
    param([Parameter(Mandatory = $true)][string]$JobId)

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)

    do {
        $status = Invoke-RestMethod `
            -Uri "$BaseUrl/api/v1/jobs/$JobId/status" `
            -Method Get

        Write-Host ("  state={0}" -f $status.state)

        if ($status.state -eq "failed") {
            $detail = $status | ConvertTo-Json -Depth 30
            throw "Job $JobId failed:`r`n$detail"
        }

        if ($status.state -eq "succeeded") {
            return $status
        }

        Start-Sleep -Seconds 2
    } while ((Get-Date) -lt $deadline)

    throw "Job $JobId timed out after $TimeoutSeconds seconds"
}

function Save-JobArtifacts {
    param(
        [Parameter(Mandatory = $true)][string]$JobId,
        [Parameter(Mandatory = $true)][string]$Name
    )

    $result = Invoke-RestMethod `
        -Uri "$BaseUrl/api/v1/jobs/$JobId/result" `
        -Method Get

    $result |
        ConvertTo-Json -Depth 50 |
        Set-Content -Path (Join-Path $OutputDir "$Name.json") -Encoding UTF8

    Invoke-WebRequest `
        -Uri "$BaseUrl/api/v1/jobs/$JobId/image.png" `
        -OutFile (Join-Path $OutputDir "$Name.png") |
        Out-Null

    return $result
}

Write-Host "[1/6] Checking health..."
$health = Invoke-RestMethod -Uri "$BaseUrl/health" -Method Get
$health | ConvertTo-Json -Depth 10

Write-Host "[2/6] Checking required API routes..."
$openApi = Invoke-RestMethod -Uri "$BaseUrl/openapi.json" -Method Get
$routes = @($openApi.paths.PSObject.Properties.Name)
$requiredRoutes = @(
    "/api/v1/graph/generate",
    "/api/v1/graph/edit",
    "/api/v1/graph/compile"
)

foreach ($route in $requiredRoutes) {
    if ($route -notin $routes) {
        throw "Missing route: $route"
    }
    Write-Host "  OK $route"
}

$baseGraph = @{
    direction = "TD"
    nodes = @(
        @{ id = "start"; label = "Start"; shape = "round" },
        @{ id = "process"; label = "Validate request"; shape = "rect" },
        @{ id = "finish"; label = "Finish"; shape = "round" }
    )
    edges = @(
        @{ from = "start"; to = "process"; label = "" },
        @{ from = "process"; to = "finish"; label = "" }
    )
}

Write-Host "[3/6] Testing COMPILE (no LLM call)..."
$compileCreated = Invoke-JsonPost `
    -Uri "$BaseUrl/api/v1/graph/compile" `
    -Payload @{ graph = $baseGraph }

Wait-DiagramJob -JobId $compileCreated.job_id | Out-Null
$compileResult = Save-JobArtifacts `
    -JobId $compileCreated.job_id `
    -Name "compile"
Write-Host "  PASS compile"

if (($health.provider -eq "openrouter") -and (-not $health.llm_configured)) {
    throw "Compile passed, but OPENAI_API_KEY is not configured. Update .env and recreate the api container."
}

Write-Host "[4/6] Testing GENERATE through the configured LLM..."
$generateCreated = Invoke-JsonPost `
    -Uri "$BaseUrl/api/v1/graph/generate" `
    -Payload @{
        text = "Start, receive an order, check inventory. If stock is available, confirm and ship the order. Otherwise notify the customer. Then finish."
    }

Wait-DiagramJob -JobId $generateCreated.job_id | Out-Null
$generateResult = Save-JobArtifacts `
    -JobId $generateCreated.job_id `
    -Name "generate"
Write-Host "  PASS generate"

Write-Host "[5/6] Testing EDIT through the configured LLM..."
$editCreated = Invoke-JsonPost `
    -Uri "$BaseUrl/api/v1/graph/edit" `
    -Payload @{
        instruction = "Add a step that emails the customer after shipment and before finish."
        current_graph = $generateResult.graph
    }

Wait-DiagramJob -JobId $editCreated.job_id | Out-Null
$editResult = Save-JobArtifacts `
    -JobId $editCreated.job_id `
    -Name "edit"
Write-Host "  PASS edit"

Write-Host "[6/6] Complete"
Write-Host "Artifacts: $OutputDir"
Write-Host "Open compile.png, generate.png, and edit.png to inspect the diagrams."
Write-Host "For OpenRouter, check its Activity page for generate/edit requests."
