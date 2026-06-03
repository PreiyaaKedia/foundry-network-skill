# 03 — Central / Cross-Subscription Private DNS

When `privatelink.*` zones live in a different RG or subscription than the spoke deployment (typical hub-and-spoke with central DNS), upstream sample-16 fails with:

```
InvalidPrivateDnsZoneIds — Private Dns Zone group ... has invalid private dns zone ids
```

The fork [PreiyaaKedia/foundry-standard-agent-central-dns](https://github.com/PreiyaaKedia/foundry-standard-agent-central-dns) (branch `cross-subscription-b`) fixes this. If you must stay on upstream, apply the Bicep patch below by hand.

## Parameter shape — per-zone `{ subscriptionId, resourceGroupName }`

In `main.bicep`:

```bicep
@description('Optional. Existing Private DNS zones. Empty entry => create locally.')
param existingDnsZones object = {}
```

In `main.bicepparam` (see [assets/existing-dns-zones.bicepparam.snippet](../assets/existing-dns-zones.bicepparam.snippet)):

```bicepparam
param existingDnsZones = {
  'privatelink.services.ai.azure.com':      { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }
  'privatelink.openai.azure.com':           { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }
  'privatelink.cognitiveservices.azure.com':{ subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }
  'privatelink.search.windows.net':         { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }
  'privatelink.blob.core.windows.net':      { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }
  'privatelink.documents.azure.com':        { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }
  'privatelink.azure-api.net':              { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }
}
```

### Behavior matrix

| `resourceGroupName` | `subscriptionId` | Outcome |
|---|---|---|
| empty | (ignored) | Template **creates** the zone in the deployment RG + links it to the VNet |
| set | empty | References existing zone in the **deployment** subscription |
| set | set | References existing zone in a **different** subscription (hub DNS) |

When an existing zone is referenced, the template **does NOT create the VNet link** — that must already exist in the hub.

## Bicep patch (if not using the fork)

In `modules-network-secured/private-endpoint-and-dns.bicep`, replace each of the 7 zone references with the cross-scope form. Example for one zone:

```bicep
var aiServicesDnsZoneSub = contains(existingDnsZones, 'privatelink.services.ai.azure.com')
  ? existingDnsZones['privatelink.services.ai.azure.com'].subscriptionId
  : subscription().subscriptionId
var aiServicesDnsZoneRg  = contains(existingDnsZones, 'privatelink.services.ai.azure.com')
  ? existingDnsZones['privatelink.services.ai.azure.com'].resourceGroupName
  : resourceGroup().name

resource aiServicesDnsZone 'Microsoft.Network/privateDnsZones@2024-06-01' existing = {
  name: 'privatelink.services.ai.azure.com'
  scope: resourceGroup(aiServicesDnsZoneSub, aiServicesDnsZoneRg)
}
```

Repeat for: `openai`, `cognitiveservices`, `search`, `blob`, `documents`, `azure-api`.

Also update `validate-existing-resources.bicep`:

```bicep
output dnsZoneExists bool = contains(existingDnsZones, zoneName)
  ? !empty(existingDnsZones[zoneName].resourceGroupName)
  : false
```

Then rebuild: `az bicep build --file main.bicep`.

## Customer / hub team responsibilities

When zones are referenced cross-sub, the deploying team owns nothing inside the hub. The hub team must:

1. **VNet link** for each `privatelink.*` zone → the workload (spoke) VNet. Without it, name resolution silently returns public IPs.
2. **RBAC**: deploying identity needs `Private DNS Zone Contributor` on the central DNS RG so the PE can register its A-record.
3. If a `DeployIfNotExists` Azure Policy auto-registers PE A-records, leave `existingDnsZones` **empty**, run the deploy, then **delete the locally-created zones** to avoid split-brain resolution.

## Migration note

Old parameter files using the **string** form (`'privatelink.x': 'rg-name'`) fail with a property-access error against the new schema. There is no compatibility shim — migrate to the object form.

## Validation

From a VM inside the spoke VNet:

```powershell
nslookup <account>.services.ai.azure.com
# Expected: a 192.168.x.x (PE IP). If you see a 20.x.x.x public IP → VNet link is missing.
```

If DNS returns a public IP after a "successful" deploy, the most likely cause is a missing VNet link from the central PDZ to the spoke VNet — the template won't create it when referencing existing zones.
