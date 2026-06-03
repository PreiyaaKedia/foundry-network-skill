<#
.SYNOPSIS
  Provision hub VNet + Azure Firewall with DNS proxy enabled.
  Outputs firewall private/public IPs to reuse downstream.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)] [string] $HubSub,
  [Parameter(Mandatory)] [string] $HubRg,
  [Parameter(Mandatory)] [string] $Location,
  [string] $HubVnetName  = "vnet-hub",
  [string] $HubVnetCidr  = "10.0.0.0/16",
  [string] $FwSubnetCidr = "10.0.1.0/26",
  [string] $FwName       = "firewall-hub",
  [string] $PolicyName   = "firewall-proxy",
  [string] $PipName      = "firewall-demo-config"
)

$ErrorActionPreference = 'Stop'
az account set --subscription $HubSub | Out-Null
az group create -n $HubRg -l $Location | Out-Null

Write-Host "[1/4] VNet + AzureFirewallSubnet"
az network vnet create -g $HubRg -n $HubVnetName `
  --address-prefix $HubVnetCidr `
  --subnet-name AzureFirewallSubnet --subnet-prefix $FwSubnetCidr | Out-Null

Write-Host "[2/4] Public IP"
az network public-ip create -g $HubRg -n $PipName `
  --sku Standard --allocation-method Static --location $Location | Out-Null

Write-Host "[3/4] Firewall policy (DNS proxy ON)"
az network firewall policy create -g $HubRg -n $PolicyName --location $Location `
  --sku Standard --enable-dns-proxy true | Out-Null

Write-Host "[4/4] Firewall"
az network firewall create -g $HubRg -n $FwName --location $Location `
  --sku AZFW_VNet --tier Standard --firewall-policy $PolicyName | Out-Null
az network firewall ip-config create -g $HubRg -n $PipName -f $FwName `
  --public-ip-address $PipName --vnet-name $HubVnetName | Out-Null

$fwPriv = az network firewall show -g $HubRg -n $FwName `
  --query "ipConfigurations[0].privateIPAddress" -o tsv
$fwPub  = az network public-ip show -g $HubRg -n $PipName --query ipAddress -o tsv

Write-Host ""
Write-Host "Firewall private IP: $fwPriv"
Write-Host "Firewall public  IP: $fwPub"
Write-Host ""
Write-Host "Next:"
Write-Host "  - scripts/create-private-dns-zones.ps1 -HubSub $HubSub -HubRg $HubRg -SpokeSub <s> -SpokeRg <r> -SpokeVnet <v>"
Write-Host "  - scripts/peer-hub-spoke.ps1"
Write-Host "  - az network vnet update -g <spoke-rg> -n <spoke-vnet> --dns-servers $fwPriv"
