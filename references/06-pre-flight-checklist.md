# 06 — Pre-flight Network Checklist

Walk this list top-to-bottom on every fresh environment, **before** clicking deploy. Most failures in references 02 / 05 / 07 are avoidable here.

## 1. Use the template — don't hand-roll the network

Use sample-16 Bicep (or the fork). Provisions in one shot: VNet, 4 sized subnets, **`Microsoft.App/environments` delegation** on the agent subnet, route tables, all 7 PDZs + VNet links + PE DNS zone groups, PEs for Foundry/OpenAI/Cog/Search/Blob/Cosmos/APIM.

A manual setup that misses any one piece — most commonly subnet delegation or a single DNS zone link — fails late during caphost creation with errors that don't point at the missing piece.

## 2. NSG rules on agent / PE / APIM subnets

Caphost needs **bidirectional VNet-to-VNet** between agent ↔ PE, and agent ↔ APIM (when APIM PE is in a peered VNet). Required rules, **above any deny**:

| Direction | Priority | Source | Source port | Destination | Dest port | Protocol | Action |
|---|---|---|---|---|---|---|---|
| Inbound | 100 | `VirtualNetwork` | `*` | `VirtualNetwork` | `*` | Any | Allow |
| Outbound | 100 | `VirtualNetwork` | `*` | `VirtualNetwork` | `*` | Any | Allow |

Notes:

- `VirtualNetwork` service tag covers the local VNet **plus all peered VNets** whose peering is `Connected`. That's what makes agent subnet reach an APIM PE in a peered VNet.
- Agent subnet must retain outbound 443 to internet / `AzureCloud` for control-plane. Don't blanket-deny.
- PE subnets have `privateEndpointNetworkPolicies` **disabled by default** → NSGs are bypassed on PE NICs. The VNet-to-VNet rule above is what matters. If someone enabled `privateEndpointNetworkPolicies`, you must add explicit per-PE allows on 443.

## 3. VNet peering (when agent VNet and APIM VNet are separate)

Verify on **both** peerings:

- `peeringState` = `Connected`
- `allowForwardedTraffic` = `true`
- `allowGatewayTransit` / `useRemoteGateways` per hub topology
- Address spaces don't overlap

A one-sided / `Initiated` peering is the #1 cause of "DNS resolves but TCP times out".

## 4. Private DNS zone linkage

For every `privatelink.*` zone, confirm a **VNet link** exists for:

- Agent / Foundry VNet
- APIM VNet (if separate)
- Hub VNet (if on-prem clients need to resolve PEs)

Missing a VNet link is **silent** — deploy succeeds, smoke test fails. Especially watch:

- `privatelink.services.ai.azure.com`
- `privatelink.openai.azure.com`
- `privatelink.cognitiveservices.azure.com`
- `privatelink.search.windows.net`
- `privatelink.blob.core.windows.net`
- `privatelink.documents.azure.com`
- `privatelink.azure-api.net`

For central DNS topologies, the VNet link is the **customer's** responsibility — the template won't create it. See [03-central-dns-cross-sub.md](./03-central-dns-cross-sub.md).

## 5. APIM private networking checklist

### Internal VNet APIM

- Integrate APIM with `privatelink.azure-api.net`
- Add **A record** in `privatelink.azure-api.net` for `<apim-name>` → APIM internal VIP
- Link the APIM VNet to that DNS zone

### StandardV2 (or any tier) with private endpoint

- Integrate the PE with `privatelink.azure-api.net`
- PE DNS zone group should auto-register A-records for **all three**:
  - `<apim-name>` (gateway)
  - `<apim-name>.management`
  - `<apim-name>.developer`
  - `<apim-name>.scm`
- Anything missing breaks API publishing or the dev portal even when the gateway itself responds.

## 6. Smoke test from inside the Foundry VNet

**Do not trust portal-side checks alone.** Spin up a tiny VM in the agent subnet (or any subnet in the Foundry VNet) and run:

```powershell
# DNS must resolve to the PE private IP
nslookup <apim-name>.azure-api.net
nslookup <account>.services.ai.azure.com
nslookup <account>.openai.azure.com
nslookup <storage>.blob.core.windows.net
nslookup <cosmos>.documents.azure.com
nslookup <search>.search.windows.net

# TCP must succeed on 443
Test-NetConnection <apim-name>.azure-api.net -Port 443
```

**Expected for every FQDN:**

- `nslookup` returns `10.x` / `172.16.x` / `192.168.x` — **never** a public IP.
- `Test-NetConnection ... -Port 443` returns `TcpTestSucceeded : True`.

Failure → cause matrix:

| Result | Likely cause |
|---|---|
| `nslookup` returns public IP | Missing VNet link from PDZ to spoke VNet; or NIC-level DNS overriding VNet DNS |
| `nslookup` correct, TCP fails | NSG, peering, or route-table problem |
| TCP works to some FQDNs but not APIM PE | Missing `*.management` / `*.developer` / `*.scm` A-records, or `privateEndpointNetworkPolicies` was manually enabled on PE subnet |

Use [scripts/smoke-test.ps1](../scripts/smoke-test.ps1) as a one-shot harness.

## 7. RBAC sanity

| Scope | Role | Why |
|---|---|---|
| Spoke RG | `Owner` (or `Contributor` + `User Access Administrator`) | Provision + assign RBAC |
| Hub RG (central DNS) | `Network Contributor` | VNet links |
| Hub PDZ RG | `Private DNS Zone Contributor` | PE A-record registration |

Without `Private DNS Zone Contributor` on the central PDZ RG, the PE deploy succeeds but the A-record write fails silently, and the smoke test resolves to the public IP.
