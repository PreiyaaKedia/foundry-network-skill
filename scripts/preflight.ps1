<#
.SYNOPSIS
  Pre-flight checks before deploying sample-16. Validates CLI version,
  extensions, subscription context, and CIDR overlap between hub/spoke.

.PARAMETER SpokeSub
.PARAMETER HubSub
.PARAMETER SpokeVnetCidr
.PARAMETER HubVnetCidr
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $SpokeSub,
  [string] $HubSub = "",
  [Parameter(Mandatory)] [string] $SpokeVnetCidr,
  [string] $HubVnetCidr = ""
)

$ErrorActionPreference = 'Stop'

function Test-Cidr($a, $b) {
  $parse = {
    param($c)
    $ip,$pfx = $c.Split('/')
    $bytes = [System.Net.IPAddress]::Parse($ip).GetAddressBytes()
    if ([System.BitConverter]::IsLittleEndian) { [Array]::Reverse($bytes) }
    $val = [System.BitConverter]::ToUInt32($bytes,0)
    $mask = [uint32]::MaxValue -shl (32 - [int]$pfx)
    [pscustomobject]@{ Net = ($val -band $mask); Mask = $mask }
  }
  $x = & $parse $a; $y = & $parse $b
  $shared = $x.Mask -band $y.Mask
  ($x.Net -band $shared) -eq ($y.Net -band $shared)
}

# 1. az version
$azv = (az version --output json | ConvertFrom-Json).'azure-cli'
if ([version]$azv -lt [version]'2.60.0') { throw "az >= 2.60 required (have $azv)" }
Write-Host "[ok] az version $azv"

# 2. firewall extension
if (-not (az extension list --query "[?name=='azure-firewall']" -o tsv)) {
  Write-Host "[install] azure-firewall extension"
  az extension add -n azure-firewall
}
Write-Host "[ok] azure-firewall extension present"

# 3. bicep
az bicep version | Out-Host

# 4. subs reachable
az account set --subscription $SpokeSub | Out-Null
Write-Host "[ok] spoke sub reachable: $(az account show --query name -o tsv)"
if ($HubSub) {
  az account set --subscription $HubSub | Out-Null
  Write-Host "[ok] hub sub reachable: $(az account show --query name -o tsv)"
  az account set --subscription $SpokeSub | Out-Null
}

# 5. CIDR overlap
if ($HubVnetCidr -and (Test-Cidr $SpokeVnetCidr $HubVnetCidr)) {
  throw "Spoke CIDR $SpokeVnetCidr overlaps hub CIDR $HubVnetCidr"
}
Write-Host "[ok] CIDR ranges do not overlap"

Write-Host ""
Write-Host "Pre-flight green. Next: deploy hub (scripts/deploy-hub-firewall.ps1) or spoke (sample-16)."
