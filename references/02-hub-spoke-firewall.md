# 02 — Hub-and-Spoke with Azure Firewall

Production-realistic topology: spoke VNet hosts Foundry + dependencies, hub VNet hosts Azure Firewall (DNS proxy ON) and all `privatelink.*` zones. All spoke egress traverses the firewall with an explicit FQDN allow-list. Jumpbox is reachable only via firewall DNAT.

## Architecture

```
INTERNET ──► AzFw PIP (e.g. 20.219.74.55)
              │ private 10.0.1.4, DNS proxy ON
HUB VNet 10.0.0.0/16
   AzureFirewallSubnet 10.0.1.0/26
   + 7 Private DNS zones (linked to BOTH VNets)
              │ VNet peering (bidirectional, allowForwardedTraffic=true)
SPOKE VNet 192.168.0.0/16
   agent-subnet-cs 192.168.7.0/24  (delegated Microsoft.App/environments)
   pe-subnet       192.168.1.0/24  (PEs + originates egress!)
   apim-subnet     192.168.3.0/24  (APIM + jumpbox)
   VNet DNS = 10.0.1.4
   UDR 0/0 → 10.0.1.4 on every spoke subnet
```

## Step 1 — Hub RG, VNet, AzureFirewallSubnet

```powershell
$hubSub  = "<hub-sub>"
$hubRg   = "rg-foundry-byovnet-pk-v1"
$loc     = "southindia"
$hubVnet = "vnet-hub"

az account set --subscription $hubSub
az group create -n $hubRg -l $loc

az network vnet create -g $hubRg -n $hubVnet `
  --address-prefix 10.0.0.0/16 `
  --subnet-name AzureFirewallSubnet --subnet-prefix 10.0.1.0/26
```

> Subnet **must** be named `AzureFirewallSubnet` (case-sensitive) and be ≥ `/26`.

## Step 2 — Firewall + policy with DNS proxy ON

```powershell
$fwPipName  = "firewall-demo-config"
$policyName = "firewall-proxy"
$fwName     = "firewall-hub"

az network public-ip create -g $hubRg -n $fwPipName `
  --sku Standard --allocation-method Static --location $loc

az network firewall policy create -g $hubRg -n $policyName --location $loc `
  --sku Standard --enable-dns-proxy true

az network firewall create -g $hubRg -n $fwName --location $loc `
  --sku AZFW_VNet --tier Standard --firewall-policy $policyName

az network firewall ip-config create -g $hubRg -n firewall-demo-config -f $fwName `
  --public-ip-address $fwPipName --vnet-name $hubVnet

# Capture both IPs — you will reuse them everywhere
$fwPrivateIp = az network firewall show -g $hubRg -n $fwName `
  --query "ipConfigurations[0].privateIPAddress" -o tsv
$fwPublicIp  = az network public-ip show -g $hubRg -n $fwPipName --query ipAddress -o tsv
```

> **DNS proxy** is the linchpin. Without it, spoke workloads can't resolve `privatelink.*` zones held in the hub.

## Step 3 — Private DNS zones in the hub

```powershell
$zones = @(
  "privatelink.services.ai.azure.com",
  "privatelink.openai.azure.com",
  "privatelink.cognitiveservices.azure.com",
  "privatelink.search.windows.net",
  "privatelink.blob.core.windows.net",
  "privatelink.documents.azure.com",
  "privatelink.azure-api.net"
)
foreach ($z in $zones) { az network private-dns zone create -g $hubRg -n $z }
```

If the customer already owns these zones centrally, **skip the create**, collect their `{ subscriptionId, resourceGroupName }`, and feed to [03-central-dns-cross-sub.md](./03-central-dns-cross-sub.md).

## Step 4 — Peering + dual VNet links

```powershell
$spokeSub  = "<spoke-sub>"
$spokeRg   = "rg-foundry-byovnet-demo"
$spokeVnet = "agent-vnet-test"

# spoke → hub
az network vnet peering create -g $spokeRg -n spoke-to-hub --vnet-name $spokeVnet `
  --remote-vnet "/subscriptions/$hubSub/resourceGroups/$hubRg/providers/Microsoft.Network/virtualNetworks/$hubVnet" `
  --allow-vnet-access --allow-forwarded-traffic

# hub → spoke
az network vnet peering create -g $hubRg -n hub-to-spoke --vnet-name $hubVnet `
  --remote-vnet "/subscriptions/$spokeSub/resourceGroups/$spokeRg/providers/Microsoft.Network/virtualNetworks/$spokeVnet" `
  --allow-vnet-access --allow-forwarded-traffic

# Link every PDZ to BOTH VNets
foreach ($z in $zones) {
  az network private-dns link vnet create -g $hubRg -n "$z-hub-link" -z $z `
    -v "/subscriptions/$hubSub/resourceGroups/$hubRg/providers/Microsoft.Network/virtualNetworks/$hubVnet" `
    --registration-enabled false
  az network private-dns link vnet create -g $hubRg -n "$z-spoke-link" -z $z `
    -v "/subscriptions/$spokeSub/resourceGroups/$spokeRg/providers/Microsoft.Network/virtualNetworks/$spokeVnet" `
    --registration-enabled false
}
```

Both peerings **must** have `peeringState=Connected` and `allowForwardedTraffic=true`. A one-sided / `Initiated` peering is the most common cause of "DNS resolves but TCP times out".

## Step 5 — Spoke VNet DNS = firewall private IP

```powershell
az network vnet update -g $spokeRg -n $spokeVnet --dns-servers $fwPrivateIp   # 10.0.1.4
```

> Any NIC with custom DNS overrides the VNet setting. Clear NIC-level DNS to inherit.

## Step 6 — UDR 0/0 → firewall on every spoke subnet

```powershell
$rtName = "spoke-rt"
az network route-table create -g $spokeRg -n $rtName --location $loc

az network route-table route create -g $spokeRg --route-table-name $rtName -n rt-firewall `
  --address-prefix 0.0.0.0/0 --next-hop-type VirtualAppliance --next-hop-ip-address $fwPrivateIp

$spokeSubnets = @("agent-subnet-cs","pe-subnet","apim-subnet","apim-outbound-subnet")
foreach ($s in $spokeSubnets) {
  az network vnet subnet update -g $spokeRg --vnet-name $spokeVnet -n $s --route-table $rtName
}
```

> **Do not** attach this route table to `AzureFirewallSubnet` in the hub — it would loop firewall egress through itself.

## Step 7 — Patch sample-16 Bicep for cross-sub DNS

If your zones live in a different sub/RG (they will, in hub-spoke), follow [03-central-dns-cross-sub.md](./03-central-dns-cross-sub.md) before running `az deployment group create`. Skipping this gives `InvalidPrivateDnsZoneIds`.

## Step 8 — Deploy sample-16 into the spoke

```powershell
az account set --subscription $spokeSub
az deployment group create -g $spokeRg --template-file main.bicep --parameters main.bicepparam
```

## Step 9 — Firewall application rules (FQDN allow-list)

Use [assets/firewall-apprules.json](../assets/firewall-apprules.json) as the known-good starting set, then iterate from deny logs (see [07-troubleshooting-matrix.md](./07-troubleshooting-matrix.md) §B). Full FQDN list and per-source-subnet justification in [08-firewall-fqdn-allowlist.md](./08-firewall-fqdn-allowlist.md).

```powershell
$rcgUrl = "https://management.azure.com/subscriptions/$hubSub/resourceGroups/$hubRg/providers/Microsoft.Network/firewallPolicies/$policyName/ruleCollectionGroups/DefaultApplicationRuleCollectionGroup?api-version=2023-09-01"
az rest --method PUT --url $rcgUrl --body "@firewall-apprules.json" --headers "Content-Type=application/json"
```

> **`pe-subnet` (192.168.1.0/24) is a source too.** The Foundry cap-host attaches NICs into PE subnet for managed storage. Forgetting this is the #1 cause of `503 service_unavailable`.

## Step 10 — Jumpbox via firewall DNAT (instead of VM public IP)

```powershell
# Detach the VM's public IP if you want pure firewall-only access
$nicId = az vm show -g $spokeRg -n <vm-name> --query "networkProfile.networkInterfaces[0].id" -o tsv
$ipCfg = az network nic show --ids $nicId --query "ipConfigurations[0].name" -o tsv
az network nic ip-config update --ids "$nicId/ipConfigurations/$ipCfg" --remove publicIPAddress

# VM private IP
$vmPrivateIp = az vm show -g $spokeRg -n <vm-name> -d --query privateIps -o tsv
```

Edit [assets/firewall-dnat.json](../assets/firewall-dnat.json):

- `sourceAddresses`: your office public IP (`curl ifconfig.me` from laptop) — `/32`
- `destinationAddresses`: firewall **PUBLIC** IP (not private — common mistake)
- `translatedAddress`: VM **PRIVATE** IP (not public)
- `destinationPorts` / `translatedPort`: `3389`

```powershell
$natUrl = "https://management.azure.com/subscriptions/$hubSub/resourceGroups/$hubRg/providers/Microsoft.Network/firewallPolicies/$policyName/ruleCollectionGroups/DefaultNetworkRuleCollectionGroup?api-version=2023-09-01"
az rest --method PUT --url $natUrl --body "@firewall-dnat.json" --headers "Content-Type=application/json"

# NSG on the VM subnet must allow inbound from AzureFirewallSubnet CIDR
az network nsg rule create -g $spokeRg --nsg-name <nsg> -n allow-rdp-from-firewall `
  --priority 2010 --direction Inbound --access Allow --protocol Tcp `
  --source-address-prefixes 10.0.1.0/26 --source-port-ranges '*' `
  --destination-address-prefixes '*' --destination-port-ranges 3389
```

After DNAT, the firewall is the *source* from the VM's perspective — NSG source must be the AzFw subnet CIDR.

Connect: `mstsc /v:<firewall-public-ip>`

### DNAT gotchas (very common)

- `destinationAddresses` set to firewall **private** IP → packets never match. Must be public.
- `translatedAddress` set to VM **public** IP → packets hairpin to internet. Must be private.
- PowerShell `$fwPip = 20.219.74.55` (no quotes) evaluates as arithmetic. **Always quote IPs.**

## Step 11 — VM internet egress

Add to the same firewall app rule collection:

```json
{
  "name": "vm-internet-poc", "priority": 200,
  "ruleCollectionType": "FirewallPolicyFilterRuleCollection",
  "action": { "type": "Allow" },
  "rules": [{
    "name": "vm-https-any", "ruleType": "ApplicationRule",
    "protocols": [
      { "port": 443, "protocolType": "Https" },
      { "port": 80,  "protocolType": "Http"  }
    ],
    "sourceAddresses": [ "192.168.3.0/24" ],
    "targetFqdns": [ "*" ]
  }]
}
```

## Step 12 — Validate end-to-end

Run [smoke-test.ps1](../scripts/smoke-test.ps1) from the jumpbox. Expected green:

- DNS resolves to `192.168.x.x` PE IPs
- TCP/443 succeeds to every Foundry FQDN
- Portal **Agents** tab loads from VM browser
- `POST /agents` REST returns 200

A `503 service_unavailable` here means the caphost is hitting a denied FQDN — query firewall logs ([07-troubleshooting-matrix.md](./07-troubleshooting-matrix.md) §B.2).
