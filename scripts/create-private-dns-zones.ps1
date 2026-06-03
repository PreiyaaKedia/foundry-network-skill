<#
.SYNOPSIS
  Create the 7 Foundry privatelink zones in the hub RG and link them to BOTH
  the hub VNet and the spoke VNet (cross-sub supported).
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

$zones = @(
  "privatelink.services.ai.azure.com",
  "privatelink.openai.azure.com",
  "privatelink.cognitiveservices.azure.com",
  "privatelink.search.windows.net",
  "privatelink.blob.core.windows.net",
  "privatelink.documents.azure.com",
  "privatelink.azure-api.net"
)

az account set --subscription $HubSub | Out-Null

$hubVnetId   = "/subscriptions/$HubSub/resourceGroups/$HubRg/providers/Microsoft.Network/virtualNetworks/$HubVnet"
$spokeVnetId = "/subscriptions/$SpokeSub/resourceGroups/$SpokeRg/providers/Microsoft.Network/virtualNetworks/$SpokeVnet"

foreach ($z in $zones) {
  Write-Host "[zone] $z"
  az network private-dns zone create -g $HubRg -n $z | Out-Null

  Write-Host "  [link] hub"
  az network private-dns link vnet create -g $HubRg -n "$z-hub-link" -z $z `
    -v $hubVnetId --registration-enabled false | Out-Null

  Write-Host "  [link] spoke"
  az network private-dns link vnet create -g $HubRg -n "$z-spoke-link" -z $z `
    -v $spokeVnetId --registration-enabled false | Out-Null
}

Write-Host ""
Write-Host "All 7 zones created and linked to hub + spoke."
