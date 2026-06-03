<#
.SYNOPSIS
  Delete a capability host (account or project level). Walks bottom-up if
  -Cascade is given: project caphosts -> project caphosts deleted -> account
  caphost. For soft-deleted accounts, use -Purge instead.

.NOTES
  Cap-host delete requires the underlying account to be LIVE. If the account
  is soft-deleted, run with -Purge to drop the account (which releases the
  caphost + serviceAssociationLink).
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $SubscriptionId,
  [Parameter(Mandatory)] [string] $ResourceGroup,
  [Parameter(Mandatory)] [string] $AccountName,
  [string] $ProjectName,
  [string] $CapHostName,
  [switch] $Purge,
  [string] $PurgeLocation
)

$ErrorActionPreference = 'Stop'
az account set --subscription $SubscriptionId | Out-Null

if ($Purge) {
  if (-not $PurgeLocation) { throw "-PurgeLocation required when -Purge is set (use the location shown by 'az cognitiveservices account list-deleted')" }
  Write-Host "[purge] $AccountName in $PurgeLocation"
  az cognitiveservices account purge --location $PurgeLocation --resource-group $ResourceGroup --name $AccountName
  Write-Host "Purge submitted. Caphost + subnet serviceAssociationLinks should clear within ~20 min."
  return
}

if (-not $CapHostName) { throw "Provide -CapHostName (find via scripts/check-caphost.ps1)" }

if ($ProjectName) {
  $url = "https://management.azure.com/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$AccountName/projects/$ProjectName/capabilityHosts/$CapHostName?api-version=2025-04-01-preview"
  Write-Host "[delete] project caphost $CapHostName under project $ProjectName"
} else {
  $url = "https://management.azure.com/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$AccountName/capabilityHosts/$CapHostName?api-version=2025-04-01-preview"
  Write-Host "[delete] account caphost $CapHostName under account $AccountName"
}

az rest --method DELETE --url $url
Write-Host ""
Write-Host "Caphost delete submitted. Verify with scripts/check-caphost.ps1."
Write-Host "Subnet unlink is async — allow up to ~20 min."
