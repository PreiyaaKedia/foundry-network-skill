# 05 — Capability Host Lifecycle, Cleanup, and Redeploy

## Mental model

```
Foundry Account
└── Capability Host (account-level)     ← owns subnet serviceAssociationLink
    └── Project
        └── Capability Host (project)   ← injects NICs into agent subnet + pe-subnet
```

**Cleanup walks bottom-up.** Skipping any level orphans the subnet's `serviceAssociationLink` and blocks the next deploy with:

```
Capability host creation failed: "The subnet '.../subnets/<agent-subnet>' is already in use."
```

The five things people miss:

1. Deleting an **agent** doesn't delete its capability host.
2. Deleting the **project** doesn't delete the **account** caphost.
3. Deleting a Cognitive Services **account** from the portal is a **soft-delete** (48h). The caphost + subnet link survive until **purge**.
4. The agent subnet can host **only one** caphost at a time. Any leftover serviceAssociationLink blocks the next deploy.
5. A "new RG in the same region" with the **same agent subnet** hits the same conflict. New RG only helps if the agent subnet is also new.

## Step 1 — Classify the situation before doing anything destructive

```powershell
# Is the account live?
az cognitiveservices account show --name <account> --resource-group <rg> --query "name" -o tsv 2>$null

# Is it soft-deleted?
az cognitiveservices account list-deleted `
  --query "[?name=='<account>'].{name:name, location:location, deletionDate:properties.deletionDate}"
```

| `show` | `list-deleted` | Path |
|---|---|---|
| Returns name | n/a | **A** — caphost is queryable, delete via script |
| Not found | Returns account | **B** — purge the soft-deleted account |
| Not found | Empty | **C** — backend cleanup in flight; wait then support ticket |

## Step 2 — Confirm caphost exists (don't trust `allowProjectManagement`)

Caphosts are sub-resources; list via REST only.

```powershell
$SUB_ID = az account show --query id -o tsv
$RG     = "<foundry-rg>"
$ACCOUNT = "<foundry-account>"

# Account-level caphost
az rest --method GET --url `
 "https://management.azure.com/subscriptions/$SUB_ID/resourceGroups/$RG/providers/Microsoft.CognitiveServices/accounts/$ACCOUNT/capabilityHosts?api-version=2025-04-01-preview" `
 --query "value[].{name:name, kind:properties.capabilityHostKind, state:properties.provisioningState}" -o table

# Project-level caphost (repeat per project)
az rest --method GET --url `
 "https://management.azure.com/subscriptions/$SUB_ID/resourceGroups/$RG/providers/Microsoft.CognitiveServices/accounts/$ACCOUNT/projects/<project>/capabilityHosts?api-version=2025-04-01-preview" `
 --query "value[].{name:name, kind:properties.capabilityHostKind, state:properties.provisioningState}" -o table
```

## Step 3 — Is the agent subnet still locked?

```powershell
$subnetId = az network vnet subnet show -g <vnet-rg> --vnet-name <vnet> --name <agent-subnet> --query id -o tsv
az network vnet subnet show --ids $subnetId --query "serviceAssociationLinks"
```

Non-empty → still owned by a caphost.

## Step 4 — Delete the caphost

### Path A — account is live

Project caphosts first, account caphost last. Use `deleteCapHost.sh` from the template folder (needs `bash`, `curl`, `jq`, `az` — run in WSL/Git Bash):

```bash
chmod +x deleteCapHost.sh
./deleteCapHost.sh
```

Prompts:
- Subscription ID
- Resource Group
- Foundry **Account** name (or project name for project-level)
- CapabilityHost name (from Step 2, typically `caphost1` / `caphostproj`)

Wait for `Capability host deletion completed successfully.` See also [scripts/cleanup-caphost.ps1](../scripts/cleanup-caphost.ps1) for an interactive wrapper.

### Path B — account already soft-deleted

`deleteCapHost.sh` returns 404 (parent gone). **Purge** instead — that drops the caphost and unlinks the subnet:

```powershell
az cognitiveservices account purge `
  --location <location-from-list-deleted> `
  --resource-group <rg> `
  --name <account>
```

Reference: <https://learn.microsoft.com/azure/ai-services/recover-purge-resources?tabs=azure-portal#purge-a-deleted-resource>

### Path C — both empty

Backend cleanup in flight. Poll Step 5. If still stuck after ~1 hour, file a support ticket — only the platform can force-clear a stuck `serviceAssociationLink`.

## Step 5 — Verify subnet is actually free

Unlink is asynchronous — give it up to ~20 min after the script reports success.

```powershell
az network vnet subnet show --ids $subnetId `
  --query "{serviceAssociationLinks: serviceAssociationLinks, ipConfigurations: ipConfigurations, delegations: delegations[].serviceName}"
```

Ready to reuse when:

- `serviceAssociationLinks` is `null` / `[]`
- `ipConfigurations` is `null` / `[]`
- `delegations` still shows `Microsoft.App/environments` (required, stays)

## "I deployed into a new RG to be safe — and it still failed"

Same-region + same-agent-subnet = same conflict. Either:

1. **Fully clean the old RG first** — walk the cleanup order, purge, then redeploy. Right answer for same architecture/region.
2. **Use a fresh agent subnet** (or different region). Useful when stuck in Path C.
3. **Reuse old RG after cleanup** — once subnet is free, redeploy in place.

## Project deletion footgun

Deleting a project leaves the **account** caphost orphaned. The account caphost owns the subnet's association link → next deploy fails. Always check Step 2 for both levels before assuming you're clean.

## `503 service_unavailable` from agents data plane

Different problem — not a caphost lifecycle issue. The caphost is up but can't reach a dependency. Most common causes:

- Firewall denies on MCR, Entra regional, MSI (`*.identity.azure.net`), or Foundry-managed storage. Check firewall deny logs ([07-troubleshooting-matrix.md](./07-troubleshooting-matrix.md) §B.2) and update FQDN allow-list ([08-firewall-fqdn-allowlist.md](./08-firewall-fqdn-allowlist.md)).
- PE subnet missing from firewall source list — the caphost originates traffic *from* the PE subnet too.
- NSG denies VNet ↔ VNet on agent subnet or PE subnet.

## Quick reference — commands

```powershell
# Set context
az account set --subscription <SUB_ID>

# List account / project caphosts (see Step 2)

# Account state
az cognitiveservices account show --name <a> -g <rg> --query name -o tsv
az cognitiveservices account list-deleted --query "[?name=='<a>']"

# Subnet association link check
az network vnet subnet show --ids "<agent-subnet-id>" --query serviceAssociationLinks

# Purge
az cognitiveservices account purge --location <loc> --resource-group <rg> --name <a>

# Redeploy
az deployment group create -g <rg> --name "deploy-$(Get-Date -Format yyyyMMddHHmmss)" `
  --template-file main.bicep --parameters main.bicepparam
```
