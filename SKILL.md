---
name: foundry-network
description: 'Deploy, troubleshoot, and harden Azure AI Foundry Standard Agent setup on private networks. USE FOR: BYO-VNet integration, Foundry capability host (caphost) deployment and cleanup, "Subnet already in use" errors, soft-deleted Cognitive Services accounts, hub-and-spoke with Azure Firewall (DNS proxy, UDR, FQDN allow-list, DNAT for jumpbox), cross-subscription / central Private DNS zones (privatelink.*), InvalidPrivateDnsZoneIds, APIM as AI / model gateway in front of Foundry (Internal VNet APIM, StandardV2 + PE, dynamic vs static model discovery, modelDiscovery metadata, account-scoped vs project-scoped APIM connection, 401/404/503 from agents), sample-16 (16-private-network-standard-agent-apim-setup) deployment and redeploy, firewall deny logs (Kusto), agent create/inference fails behind APIM or firewall. Triggers: "deploy foundry behind firewall", "central DNS", "agent subnet stuck", "caphost cleanup", "APIM gateway connection", "service_unavailable agent", "InvalidPrivateDnsZoneIds", "BYO vnet foundry".'
---

# Foundry Private Network Skill

End-to-end deployment + troubleshooting playbook for Azure AI Foundry Standard Agent setup on a private network — covering BYO-VNet, hub-and-spoke with Azure Firewall, central Private DNS, and APIM as a model gateway.

## Decision Tree — load the reference you need

Pick the matching scenario, then read the linked reference. **Do not load everything**; each reference is self-contained.

| User situation | Load |
|---|---|
| First-time deploy of sample-16 BYO-VNet into a single spoke (no firewall, no central DNS) | [01-byo-vnet-deployment.md](./references/01-byo-vnet-deployment.md) |
| Production hub-and-spoke with Azure Firewall in front of Foundry (DNS proxy, UDR, FQDN allow-list, DNAT jumpbox) | [02-hub-spoke-firewall.md](./references/02-hub-spoke-firewall.md) |
| Private DNS zones live in a different RG or subscription (hub DNS) → `InvalidPrivateDnsZoneIds` or want to wire central DNS | [03-central-dns-cross-sub.md](./references/03-central-dns-cross-sub.md) |
| APIM in front of Foundry as model gateway (Internal VNet APIM, StandardV2+PE, dynamic discovery, MI vs key auth, account vs project connection) | [04-apim-gateway.md](./references/04-apim-gateway.md) |
| Redeploy fails: `Subnet already in use`, soft-deleted account, stuck caphost, agents API returns 503 | [05-caphost-and-redeploy.md](./references/05-caphost-and-redeploy.md) |
| Pre-flight network validation (NSGs, peering, PDZ links, smoke test from VM) before / after a deploy | [06-pre-flight-checklist.md](./references/06-pre-flight-checklist.md) |
| Symptom → root-cause lookup, Kusto queries on `AzureDiagnostics` / `AZFW*` tables | [07-troubleshooting-matrix.md](./references/07-troubleshooting-matrix.md) |
| Need full Azure Firewall FQDN allow-list (Foundry data plane, MSI, Entra, MCR, Geneva telemetry, storage) | [08-firewall-fqdn-allowlist.md](./references/08-firewall-fqdn-allowlist.md) |

## Mental model — read this once

```
Foundry Account
└── Capability Host (account-level)   ← owns serviceAssociationLink on agent subnet
    └── Project
        └── Capability Host (project) ← injects NICs into agent subnet + pe-subnet
```

Cleanup is **bottom-up**: project caphost → project → account caphost → account → **purge** account. Skipping any level orphans the subnet's `serviceAssociationLink` and blocks the next deploy with `Subnet already in use`.

The agent subnet must be **delegated to `Microsoft.App/environments`**. The PE subnet *originates* egress traffic too (Foundry-managed storage) — include it in all firewall source lists.

## Core principles (apply to every scenario)

1. **Treat the caphost as the long-lived resource.** Projects and agents are cheap to recreate; the caphost owns the network bond. Always pair `az cognitiveservices account delete` with `az cognitiveservices account purge` — soft-delete keeps the caphost alive for 48h.
2. **One caphost per agent subnet.** Redeploying into a new RG in the *same region* with the *same agent subnet* will hit the same conflict.
3. **Verify from inside the VNet.** Portal and `az` control plane lie about data-plane reachability. Always smoke-test with `nslookup` + `Test-NetConnection` from a VM in the agent VNet (see [06-pre-flight-checklist.md](./references/06-pre-flight-checklist.md)).
4. **DNS proxy + UDR are the two halves of firewall-in-the-path.** Without DNS proxy the spoke can't resolve `privatelink.*` zones held in the hub; without UDR egress never reaches the firewall.
5. **Use the fork** [PreiyaaKedia/foundry-standard-agent-central-dns](https://github.com/PreiyaaKedia/foundry-standard-agent-central-dns) (branch `cross-subscription-b`) whenever you need (a) cross-sub private DNS, (b) account-scoped APIM connection, or (c) ABAC-scoped Blob RBAC for shared storage accounts. Upstream sample-16 does not yet support these.

## Self-deploy procedure (given a problem statement)

When asked to *do* the deployment, follow this order:

1. **Interview the user** to fill the parameter matrix in [00-parameters-template.md](./references/00-parameters-template.md). Do not guess subscription IDs, CIDRs, region, or whether DNS is central.
2. **Pick the topology** from the decision tree above and load that reference.
3. **Run the pre-flight CIDR / RBAC / extension check** — [scripts/preflight.ps1](./scripts/preflight.ps1).
4. **Provision hub first** (if applicable) — [scripts/deploy-hub-firewall.ps1](./scripts/deploy-hub-firewall.ps1), then PDZ creation + dual VNet links.
5. **Patch sample-16 Bicep** for cross-sub DNS if needed — see [03-central-dns-cross-sub.md](./references/03-central-dns-cross-sub.md) §Bicep changes.
6. **Deploy sample-16** into the spoke RG.
7. **Smoke-test from a VM in the agent VNet** — [scripts/smoke-test.ps1](./scripts/smoke-test.ps1).
8. **Apply firewall FQDN rules** iteratively from deny logs — [08-firewall-fqdn-allowlist.md](./references/08-firewall-fqdn-allowlist.md) is the known-good starting set.
9. **Create the first agent via REST** from the VM (portal won't work for Internal-VNet APIM) — snippets in [04-apim-gateway.md](./references/04-apim-gateway.md) §Scenario 1.

## Troubleshoot procedure (given a symptom)

1. Look the symptom up in [07-troubleshooting-matrix.md](./references/07-troubleshooting-matrix.md).
2. If the symptom is `Subnet already in use` / `503 service_unavailable` / stuck redeploy → [05-caphost-and-redeploy.md](./references/05-caphost-and-redeploy.md).
3. If the symptom is "no models / agent inference fails" with APIM in the path → [04-apim-gateway.md](./references/04-apim-gateway.md) Scenarios 2–3.
4. If the symptom is "deploy fails with `InvalidPrivateDnsZoneIds`" → [03-central-dns-cross-sub.md](./references/03-central-dns-cross-sub.md).
5. If the symptom is firewall denies in logs → [08-firewall-fqdn-allowlist.md](./references/08-firewall-fqdn-allowlist.md) + Kusto queries in [07-troubleshooting-matrix.md](./references/07-troubleshooting-matrix.md) §B.

## Assets

- [assets/firewall-apprules.json](./assets/firewall-apprules.json) — full Foundry FQDN allow-list (PUT-ready)
- [assets/firewall-dnat.json](./assets/firewall-dnat.json) — DNAT template for jumpbox RDP
- [assets/existing-dns-zones.bicepparam.snippet](./assets/existing-dns-zones.bicepparam.snippet) — cross-sub DNS parameter shape
- [assets/main.bicepparam.template](./assets/main.bicepparam.template) — sample-16 parameters scaffold

## Scripts

- [scripts/preflight.ps1](./scripts/preflight.ps1) — extension + RBAC + CIDR overlap checks
- [scripts/deploy-hub-firewall.ps1](./scripts/deploy-hub-firewall.ps1) — hub VNet + AzFw (DNS proxy) + policy
- [scripts/create-private-dns-zones.ps1](./scripts/create-private-dns-zones.ps1) — 7 zones + dual VNet links
- [scripts/peer-hub-spoke.ps1](./scripts/peer-hub-spoke.ps1) — bidirectional peering
- [scripts/check-caphost.ps1](./scripts/check-caphost.ps1) — list account+project caphosts and subnet link state
- [scripts/cleanup-caphost.ps1](./scripts/cleanup-caphost.ps1) — interactive caphost deleter (wraps deleteCapHost.sh logic)
- [scripts/smoke-test.ps1](./scripts/smoke-test.ps1) — nslookup + TCP/443 + agents REST round-trip
