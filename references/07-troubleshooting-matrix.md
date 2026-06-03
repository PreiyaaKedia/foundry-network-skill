# 07 — Troubleshooting Matrix

Look the symptom up; click through to the deeper reference.

## A. Symptom → root cause → fix

| Symptom | Root cause | Fix |
|---|---|---|
| `Capability host creation failed: subnet already in use` | Stale `serviceAssociationLink` from a prior caphost (account or project level). Often hidden by a soft-deleted account. | [05-caphost-and-redeploy.md](./05-caphost-and-redeploy.md) — classify (live / soft-deleted / Path C), then delete caphost or purge account. |
| `InvalidPrivateDnsZoneIds` on Bicep deploy | Template hard-codes zones to deployment sub/RG; zones live elsewhere. | [03-central-dns-cross-sub.md](./03-central-dns-cross-sub.md) — use per-zone `{ subscriptionId, resourceGroupName }` schema. |
| Agents tab empty in Foundry portal (from laptop) | Account has `publicNetworkAccess=Disabled`; data plane unreachable from public internet. | Open portal from a browser on a VM **inside** the agent VNet. |
| Agent **list** works in portal but **create** fails | Static model discovery OK for list; create needs the discovered model list. APIM dynamic-discovery is broken or misconfigured. | [04-apim-gateway.md](./04-apim-gateway.md) Scenarios 2–3. |
| `503 service_unavailable` from agents data plane | Caphost can't reach a dependency: MCR, Entra regional, MSI (`*.identity.azure.net`), or Foundry-managed storage. | Query firewall denies (§B.2); update [08-firewall-fqdn-allowlist.md](./08-firewall-fqdn-allowlist.md). Don't forget `pe-subnet` as a source. |
| Agent inference returns "model not found" | Foundry hit `/deployments` got wrong/empty payload → cached empty model list. | [04-apim-gateway.md](./04-apim-gateway.md) Scenario 2 + Scenario 3 shape contract. |
| `401 Unauthorized` on inference with MI | "Subscription required" still enabled on APIM API, or wrong token audience. | [04-apim-gateway.md](./04-apim-gateway.md) Scenario 4. |
| Connection vanished after deleting a project | Connection was project-scoped. | [04-apim-gateway.md](./04-apim-gateway.md) Scenario 5 — use account-scoped connection (fork). |
| `nslookup` from VM returns public IP | NIC-level DNS overriding VNet DNS, **or** PDZ not linked to spoke VNet. | Clear NIC DNS; verify VNet links per zone ([06-pre-flight-checklist.md](./06-pre-flight-checklist.md) §4). |
| `Test-NetConnection` returns wrong / unexpected IP | PowerShell `$var = 20.x.x.x` (no quotes) evaluates as arithmetic → garbage. | Always quote IPs: `$fwPip = "20.219.74.55"`. |
| RDP to firewall PIP times out | DNAT used firewall **private** IP as destination, OR translated to VM **public** IP. | Destination = fw PIP. Translated = VM private IP. ([02-hub-spoke-firewall.md](./02-hub-spoke-firewall.md) Step 10). |
| `AZFW*` Kusto tables empty | Diagnostic setting in legacy `AzureDiagnostics` mode. | Recreate with `--export-to-resource-specific true`, or query the `AzureDiagnostics` table directly (§B). |
| VM has no internet at all after firewall | Cap-host UDR sends 0/0 to fw but no app rule allows VM subnet egress. | Add `vm-internet-poc` rule ([02-hub-spoke-firewall.md](./02-hub-spoke-firewall.md) Step 11). |
| Cap-host telemetry denies originate from `pe-subnet` | PE subnet *also* originates traffic (Foundry-managed storage). | Add `192.168.1.0/24` (or your PE CIDR) to firewall source lists. |
| Deploy succeeded but agent create returns 403 on storage | Upstream broad `Storage Blob Data Contributor` grant was overwritten or missing on redeploy. | Use the fork — scoped `Storage Blob Data Owner` with ABAC condition on `<workspaceId>*-azureml-agent` containers. |
| Cross-region redeploy "to be safe" still fails | Same agent subnet still owned by stale caphost. | New RG only helps if **agent subnet is also new**. See [05-caphost-and-redeploy.md](./05-caphost-and-redeploy.md). |
| Portal hangs creating APIM connection on Internal-VNet APIM | Portal UI doesn't support that path. | Go programmatic ([04-apim-gateway.md](./04-apim-gateway.md) Scenario 1). |
| Old `main.bicepparam` errors with property-access error | Old string-form `existingDnsZones` not compatible with new schema. | Migrate to object form ([03-central-dns-cross-sub.md](./03-central-dns-cross-sub.md)). |

## B. Kusto queries (Azure Firewall logs)

Works against the legacy `AzureDiagnostics` table (default). If diag setting uses `--export-to-resource-specific true`, swap to `AZFWApplicationRule` / `AZFWNetworkRule` / `AZFWNatRule` / `AZFWDnsQuery`.

### B.1 All denies in last hour (parsed)

```kusto
AzureDiagnostics
| where TimeGenerated > ago(1h)
| where ResourceType == "AZUREFIREWALLS"
| where Category == "AzureFirewallApplicationRule"
| where msg_s contains "Deny"
| extend Source      = extract(@"from ([\d\.]+):(\d+)", 1, msg_s),
         Destination = extract(@"to ([^:\s]+):(\d+)", 1, msg_s),
         Port        = extract(@"to [^:\s]+:(\d+)", 1, msg_s)
| project TimeGenerated, Source, Destination, Port, msg_s
| order by TimeGenerated desc
```

### B.2 Distinct denied FQDNs (use this to build the allow-list)

```kusto
AzureDiagnostics
| where TimeGenerated > ago(1h)
| where ResourceType == "AZUREFIREWALLS"
| where Category == "AzureFirewallApplicationRule"
| where msg_s contains "Deny"
| extend Source = extract(@"from ([\d\.]+):", 1, msg_s),
         Fqdn   = extract(@"to ([^:\s]+):", 1, msg_s)
| summarize Hits = count(), LastSeen = max(TimeGenerated) by Source, Fqdn
| order by Hits desc
```

### B.3 DNS proxy lookups

```kusto
AzureDiagnostics
| where TimeGenerated > ago(1h)
| where ResourceType == "AZUREFIREWALLS"
| where Category == "AzureFirewallDnsProxy"
| project TimeGenerated, msg_s
| order by TimeGenerated desc
```

## C. Triage flowchart

1. **Does `nslookup` from a VM in the agent VNet return a private IP?**
   No → DNS problem. Check VNet link, NIC DNS, firewall DNS proxy ([06-pre-flight-checklist.md](./06-pre-flight-checklist.md) §4 + [02-hub-spoke-firewall.md](./02-hub-spoke-firewall.md) Step 5).
2. **Does `Test-NetConnection -Port 443` succeed?**
   No → NSG, peering, or UDR. Check peering state, VNet-to-VNet allow, route table next hop.
3. **Does `POST /agents` from inside the VNet return 200?**
   - 401 → token audience / "Subscription required" still on (APIM MI auth).
   - 404 model not found → discovery shape ([04-apim-gateway.md](./04-apim-gateway.md) Scenario 3).
   - 503 → firewall denies. Run §B.2. Often: MCR, Entra regional, MSI, PE subnet source missing.
4. **Did deploy fail with `Subnet already in use`?** → [05-caphost-and-redeploy.md](./05-caphost-and-redeploy.md).
5. **Did deploy fail with `InvalidPrivateDnsZoneIds`?** → [03-central-dns-cross-sub.md](./03-central-dns-cross-sub.md).
