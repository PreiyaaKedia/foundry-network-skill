# 08 — Firewall FQDN Allow-list (Foundry behind AzFw)

The full FQDN allow-list we arrived at after iterating through every Deny in firewall logs for sample-16 behind Azure Firewall. Use [assets/firewall-apprules.json](../assets/firewall-apprules.json) directly — this doc is the *why* + per-source-subnet breakdown.

> **Critical:** `pe-subnet` (private-endpoint subnet, e.g. `192.168.1.0/24`) is a **source** of egress too — the Foundry caphost attaches NICs into PE subnet for Foundry-managed storage. Omitting it from source lists is the #1 cause of `503 service_unavailable` from agents data plane.

## Sources to include

Use the actual CIDRs of the agent / PE / APIM / APIM-outbound subnets. Reference example:

| Subnet | CIDR | Role |
|---|---|---|
| `agent-subnet-cs` | `192.168.7.0/24` | Caphost NICs (Foundry data plane, MCR, Entra, MSI) |
| `pe-subnet` | `192.168.1.0/24` | PEs + Foundry-managed storage egress, Geneva telemetry |
| `apim-subnet` | `192.168.3.0/24` | APIM gateway + jumpbox |
| `apim-outbound-subnet` | `192.168.4.0/24` | APIM StandardV2 outbound (Geneva telemetry) |

## FQDN groups (and which sources need each)

| Rule | FQDNs | Source subnets | Used by |
|---|---|---|---|
| **aiservices-data** | `*.openai.azure.com`, `*.search.windows.net`, `*.blob.core.windows.net`, `*.queue.core.windows.net`, `*.table.core.windows.net`, `*.file.core.windows.net`, `*.documents.azure.com`, `*.azure-api.net`, `*.services.ai.azure.com`, `*.cognitiveservices.azure.com` | agent, PE, APIM | Foundry data plane + caphost backends + APIM. Notice **all 4 storage subdomains** (blob, queue, table, file). |
| **entra** | `login.microsoftonline.com`, `*.login.microsoftonline.com`, `login.microsoft.com`, `*.login.microsoft.com`, `login.windows.net` | All | Entra token acquisition (regional CDNs hit `*.login.microsoft.com`) |
| **msi-identity** | `*.identity.azure.net` | agent | Managed identity (e.g. `control-<region>.identity.azure.net`) |
| **management** | `management.azure.com`, `*.management.azure.com` | All | ARM control plane |
| **graph** | `graph.microsoft.com` | All | Entra graph lookups |
| **container-registry** | `mcr.microsoft.com`, `*.data.mcr.microsoft.com`, `*.azurecr.io` | agent, PE | Caphost container image pulls (mandatory) |
| **geneva-monitoring** | `*.prod.warm.ingest.monitor.core.windows.net`, `*.prod.hot.ingest.monitor.core.windows.net`, `*.prod.microsoftmetrics.com`, `*.prod.monitoring.core.windows.net`, `azureprofiler.trafficmanager.net`, `*.monitor.azure.com`, `*.in.applicationinsights.azure.com`, `dc.applicationinsights.azure.com`, `dc.applicationinsights.microsoft.com` | All including APIM outbound | APIM + Foundry internal Geneva telemetry. Without these the agent comes up but emits constant denies. |
| **vm-internet-poc** (optional) | `*` on 80/443 | jumpbox subnet only | General browser internet for jumpbox; remove for prod. |

## Apply

```powershell
$rcgUrl = "https://management.azure.com/subscriptions/$hubSub/resourceGroups/$hubRg/providers/Microsoft.Network/firewallPolicies/$policyName/ruleCollectionGroups/DefaultApplicationRuleCollectionGroup?api-version=2023-09-01"
az rest --method PUT --url $rcgUrl --body "@firewall-apprules.json" --headers "Content-Type=application/json"
```

## Iterate from logs (don't pre-guess everything)

Apply the known-good set above, run a real workload (create + invoke an agent), then run §B.2 in [07-troubleshooting-matrix.md](./07-troubleshooting-matrix.md):

```kusto
AzureDiagnostics
| where TimeGenerated > ago(1h)
| where ResourceType == "AZUREFIREWALLS"
| where Category == "AzureFirewallApplicationRule"
| where msg_s contains "Deny"
| extend Source = extract(@"from ([\d\.]+):", 1, msg_s),
         Fqdn   = extract(@"to ([^:\s]+):", 1, msg_s)
| summarize Hits = count() by Source, Fqdn
| order by Hits desc
```

Add any new denied FQDN to the relevant rule (match by source subnet so you don't blanket-allow), re-PUT, repeat. New regions / new model SKUs sometimes introduce new telemetry endpoints — this loop catches them.
