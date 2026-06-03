<#
.SYNOPSIS
  Run from a VM INSIDE the Foundry agent VNet. Validates DNS resolves to
  private IPs and TCP/443 succeeds for every Foundry-related FQDN.

  Optionally exercises an agent create round-trip via REST.

.EXAMPLE
  .\smoke-test.ps1 -Account aiservices-newhhxt -Project projecthhxt `
                   -Storage stgxyz -Cosmos cosmosxyz -Search searchxyz `
                   -Apim apim-xyz
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $Account,
  [Parameter(Mandatory)] [string] $Project,
  [string] $Storage,
  [string] $Cosmos,
  [string] $Search,
  [string] $Apim,
  [switch] $CreateAgent
)

$ErrorActionPreference = 'Continue'
$pass = 0; $fail = 0

function Check($fqdn) {
  $script:total++
  Write-Host ("[{0,-55}] " -f $fqdn) -NoNewline
  try {
    $ips = (Resolve-DnsName -Name $fqdn -Type A -ErrorAction Stop |
            Where-Object { $_.IPAddress }).IPAddress
    if (-not $ips) { Write-Host "DNS empty" -ForegroundColor Red; $script:fail++; return }
    $ip = $ips[0]
    $isPrivate = $ip -match '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)'
    $tcp = Test-NetConnection $fqdn -Port 443 -WarningAction SilentlyContinue
    if ($isPrivate -and $tcp.TcpTestSucceeded) {
      Write-Host ("OK   {0}" -f $ip) -ForegroundColor Green; $script:pass++
    } elseif (-not $isPrivate) {
      Write-Host ("PUBLIC IP {0} — PDZ link missing?" -f $ip) -ForegroundColor Red; $script:fail++
    } else {
      Write-Host ("priv {0} but TCP/443 failed — NSG/UDR/peering?" -f $ip) -ForegroundColor Yellow; $script:fail++
    }
  } catch { Write-Host "DNS error: $_" -ForegroundColor Red; $script:fail++ }
}

Write-Host "=== Foundry FQDN smoke test ==="
Check "$Account.services.ai.azure.com"
Check "$Account.openai.azure.com"
Check "$Account.cognitiveservices.azure.com"
if ($Storage) { Check "$Storage.blob.core.windows.net" }
if ($Cosmos)  { Check "$Cosmos.documents.azure.com" }
if ($Search)  { Check "$Search.search.windows.net" }
if ($Apim)    { Check "$Apim.azure-api.net" }

Write-Host ""
Write-Host "Pass: $pass   Fail: $fail"

if ($CreateAgent) {
  Write-Host ""
  Write-Host "=== Agent create round-trip ==="
  $tok = az account get-access-token --resource "https://ai.azure.com" --query accessToken -o tsv
  $hdr = @{ Authorization = "Bearer $tok"; "Content-Type" = "application/json" }
  $body = @{
    name = "smoke-test-$([guid]::NewGuid().Guid.Substring(0,8))"
    definition = @{ kind = "prompt"; model = "<connection>/<deployment>"; instructions = "say hi" }
  } | ConvertTo-Json -Depth 5
  try {
    $r = Invoke-RestMethod -Method Post `
      -Uri "https://$Account.services.ai.azure.com/api/projects/$Project/agents?api-version=v1" `
      -Headers $hdr -Body $body
    Write-Host ("Created agent: {0}" -f $r.name) -ForegroundColor Green
  } catch {
    Write-Host "Agent create failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "503 service_unavailable => firewall denies (see references/07 §B.2)"
    Write-Host "404 model not found     => APIM discovery shape (see references/04 Scenarios 2-3)"
    Write-Host "401                     => token audience / 'Subscription required' on APIM"
  }
}
