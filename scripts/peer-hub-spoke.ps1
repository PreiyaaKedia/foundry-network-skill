<#
.SYNOPSIS
  Bidirectional VNet peering between hub and spoke with allowForwardedTraffic=true.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $HubSub,
  [Parameter(Mandatory)] [string] $HubRg,
  [Parameter(Mandatory)] [string] $HubVnet,
  [Parameter(Mandatory)] [string] $SpokeSub,
  [Parameter(Mandatory)] [string] $SpokeRg,
  [Parameter(Mandatory)] [string] $SpokeVnet
)

$ErrorActionPreference = 'Stop'

$hubVnetId   = "/subscriptions/$HubSub/resourceGroups/$HubRg/providers/Microsoft.Network/virtualNetworks/$HubVnet"
$spokeVnetId = "/subscriptions/$SpokeSub/resourceGroups/$SpokeRg/providers/Microsoft.Network/virtualNetworks/$SpokeVnet"

az account set --subscription $SpokeSub | Out-Null
Write-Host "[peer] spoke -> hub"
az network vnet peering create -g $SpokeRg -n spoke-to-hub --vnet-name $SpokeVnet `
  --remote-vnet $hubVnetId --allow-vnet-access --allow-forwarded-traffic | Out-Null

az account set --subscription $HubSub | Out-Null
Write-Host "[peer] hub -> spoke"
az network vnet peering create -g $HubRg -n hub-to-spoke --vnet-name $HubVnet `
  --remote-vnet $spokeVnetId --allow-vnet-access --allow-forwarded-traffic | Out-Null

Write-Host ""
Write-Host "Verify both peerings show peeringState=Connected:"
Write-Host "  az network vnet peering show -g $SpokeRg --vnet-name $SpokeVnet -n spoke-to-hub --query peeringState -o tsv"
Write-Host "  az network vnet peering show -g $HubRg --vnet-name $HubVnet -n hub-to-spoke --query peeringState -o tsv"
