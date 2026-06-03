# 01 — BYO-VNet Deployment (single spoke, no firewall)

Use this when the customer wants a private Foundry Standard Agent setup in a single VNet they already own (or want the template to create), with **locally-created** Private DNS zones and **no central firewall**. This is the simplest path.

## What sample-16 provisions

The Bicep template at `foundry-samples-latest/infrastructure/infrastructure-setup-bicep/16-private-network-standard-agent-apim-setup/main.bicep` deploys, in one shot:

- VNet + 4 subnets (agent, PE, APIM, APIM-outbound) with correct sizes & delegation
- **Agent subnet delegated to `Microsoft.App/environments`** (mandatory for caphost)
- Route tables, NSGs, effective routes
- All 7 `privatelink.*` zones, VNet links, PE DNS zone groups
- Private endpoints for: Foundry account, OpenAI, Cognitive Services, AI Search, Blob, Cosmos, APIM
- Foundry account (`publicNetworkAccess=Disabled`) + project
- APIM (Internal VNet or StandardV2+PE depending on params)
- Account-level + project-level capability hosts

A **manual** setup that misses any one of these — most commonly subnet delegation or a missing DNS zone link — fails late during caphost creation, with errors that don't point at the missing piece. **Use the template; don't hand-roll the network.**

## Prerequisites

- See [00-parameters-template.md](./00-parameters-template.md) items 1–8, 20–21
- `az` ≥ 2.60, `az bicep upgrade` run, Owner or equivalent on the spoke RG

## Deploy

```powershell
$SUB = "<spoke-sub-id>"
$RG  = "<spoke-rg>"
$LOC = "<region>"

az account set --subscription $SUB
az group create -n $RG -l $LOC

# Use the fork if you need scoped Blob RBAC or account-scoped connection later
git clone -b cross-subscription-b https://github.com/PreiyaaKedia/foundry-standard-agent-central-dns.git
cd .\foundry-standard-agent-central-dns\infrastructure\infrastructure-setup-bicep\16-private-network-standard-agent-apim-setup

# Edit main.bicepparam — use ./assets/main.bicepparam.template as scaffold
code .\main.bicepparam

az bicep build --file main.bicep
az deployment group create -g $RG --template-file main.bicep --parameters main.bicepparam
```

Expect ~25-40 min. The longest steps are APIM provisioning and the project-level caphost creation.

## Verify

Run [smoke-test.ps1](../scripts/smoke-test.ps1) from a VM placed in the agent VNet. **Do not test from your laptop** — `publicNetworkAccess=Disabled` intentionally blocks public callers, so portal "Agents" tab and REST will fail from outside the VNet.

Expected green state:

- `nslookup <account>.services.ai.azure.com` → returns a `192.168.x.x` PE IP (never a public IP)
- `Test-NetConnection <account>.services.ai.azure.com -Port 443` → `TcpTestSucceeded : True`
- Portal **Agents** tab loads when opened from a browser on the VM
- Agent create via REST returns 200 (see [04-apim-gateway.md](./04-apim-gateway.md) §Scenario 1 for the exact REST body)

## Cleanup (so the next deploy doesn't hit "Subnet already in use")

This is the part everyone gets wrong. Do **not** just delete the RG.

Walk bottom-up:

1. Delete project caphost (`scripts/check-caphost.ps1` to find it, then `scripts/cleanup-caphost.ps1`)
2. Delete project
3. Delete **account** caphost
4. Delete account (`az cognitiveservices account delete`)
5. **Purge** account (`az cognitiveservices account purge`) — Cognitive Services soft-deletes for 48h, and the caphost + subnet `serviceAssociationLink` survive until purge.
6. Verify subnet is free: `az network vnet subnet show --ids <id> --query serviceAssociationLinks` should be empty.

Full detail + recovery paths in [05-caphost-and-redeploy.md](./05-caphost-and-redeploy.md).
