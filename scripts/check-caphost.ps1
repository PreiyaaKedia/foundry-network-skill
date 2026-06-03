<#
.SYNOPSIS
  List account-level + project-level capability hosts for a Foundry account,
  and report the agent subnet's serviceAssociationLinks state.

.DESCRIPTION
  Caphosts are sub-resources — `az cognitiveservices account show` does NOT
  surface them. Always query via REST.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $SubscriptionId,
  [Parameter(Mandatory)] [string] $ResourceGroup,
  [Parameter(Mandatory)] [string] $AccountName,
  [string[]] $Projects = @(),
  [string] $VnetRg,
  [string] $VnetName,
  [string] $AgentSubnetName
)

$ErrorActionPreference = 'Stop'
az account set --subscription $SubscriptionId | Out-Null

Write-Host "=== Account-level caphost ==="
az rest --method GET --url `
 "https://management.azure.com/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$AccountName/capabilityHosts?api-version=2025-04-01-preview" `
 --query "value[].{name:name, kind:properties.capabilityHostKind, state:properties.provisioningState}" -o table

foreach ($p in $Projects) {
  Write-Host ""
  Write-Host "=== Project caphost: $p ==="
  az rest --method GET --url `
   "https://management.azure.com/subscriptions/$SubscriptionId/resourceGroups/$ResourceGroup/providers/Microsoft.CognitiveServices/accounts/$AccountName/projects/$p/capabilityHosts?api-version=2025-04-01-preview" `
   --query "value[].{name:name, kind:properties.capabilityHostKind, state:properties.provisioningState}" -o table
}

Write-Host ""
Write-Host "=== Account state ==="
$live = az cognitiveservices account show --name $AccountName -g $ResourceGroup --query "name" -o tsv 2>$null
if ($live) {
  Write-Host "live: $live"
} else {
  Write-Host "not live; checking soft-delete..."
  az cognitiveservices account list-deleted `
    --query "[?name=='$AccountName'].{name:name, location:location, deletionDate:properties.deletionDate}" -o table
}

if ($VnetRg -and $VnetName -and $AgentSubnetName) {
  Write-Host ""
  Write-Host "=== Agent subnet serviceAssociationLinks ==="
  $subnetId = az network vnet subnet show -g $VnetRg --vnet-name $VnetName --name $AgentSubnetName --query id -o tsv
  az network vnet subnet show --ids $subnetId `
    --query "{serviceAssociationLinks: serviceAssociationLinks, ipConfigurations: ipConfigurations, delegations: delegations[].serviceName}"
  Write-Host ""
  Write-Host "Subnet free when serviceAssociationLinks=[] AND ipConfigurations=[]. delegations should still list Microsoft.App/environments."
}
