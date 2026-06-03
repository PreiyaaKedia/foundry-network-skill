# Parameter Template — interview the user before deploying

Fill this in before running anything. Do not guess. Most failures upstream are caused by skipping items 5, 7, 8, or 9.

| # | Parameter | Example | Notes |
|---|---|---|---|
| 1 | Spoke subscription ID | `00000000-...` | Where AI Foundry, APIM, Cosmos, Storage, Search live |
| 2 | Spoke resource group | `rg-foundry-byovnet-demo` | New or existing |
| 3 | Region | `southindia` | Must match across hub + spoke for cross-region latency reasons |
| 4 | Spoke VNet name / CIDR | `agent-vnet-test` / `192.168.0.0/16` | Reserve `/24` subnets, no overlap with hub |
| 5 | Agent subnet name / CIDR | `agent-subnet-cs` / `192.168.7.0/24` | Will be delegated to `Microsoft.App/environments` |
| 6 | PE subnet name / CIDR | `pe-subnet` / `192.168.1.0/24` | Hosts private endpoints; *also originates egress traffic* |
| 7 | APIM subnet name / CIDR | `apim-subnet` / `192.168.3.0/24` | Where APIM is injected (Internal VNet) or its PE lives |
| 8 | Topology | `single-spoke` \| `hub-spoke-firewall` | Determines whether to load reference 02 |
| 9 | DNS topology | `local` \| `central-same-sub` \| `central-cross-sub` | Determines whether to load reference 03 + fork Bicep |
| 10 | Hub subscription ID | `00000000-...` | Only if DNS or firewall lives in a different sub |
| 11 | Hub RG | `rg-foundry-byovnet-pk-v1` | Where AzFw + PDZs live |
| 12 | Hub VNet / CIDR | `vnet-hub` / `10.0.0.0/16` | Must contain `AzureFirewallSubnet` ≥ /26 |
| 13 | Existing PDZ owners (per zone) | `{ sub, rg }` | All 7 `privatelink.*` zones — see reference 03 |
| 14 | APIM in the path? | `none` \| `internal-vnet` \| `standardv2-pe` | Determines whether to load reference 04 |
| 15 | APIM auth mode | `ApiKey` \| `ProjectManagedIdentity` \| `both` | See reference 04 Scenario 4 |
| 16 | Model discovery mode | `static` \| `dynamic-default-paths` \| `dynamic-custom-paths` | See reference 04 Scenario 2 |
| 17 | APIM connection scope | `project` \| `account` | Use `account` for shared envs; needs fork |
| 18 | Jumpbox required? | `yes` \| `no` | If yes, reference 02 §Step 10 (DNAT) |
| 19 | Office public IP (for DNAT) | `203.0.113.10/32` | `curl ifconfig.me` from user's laptop |
| 20 | Foundry account name | `aiservices-newhhxt` | Must be globally unique; `publicNetworkAccess=Disabled` |
| 21 | Project name | `projecthhxt` | |

## Required RBAC for the deploying identity

| Scope | Role | Why |
|---|---|---|
| Spoke RG | `Owner` or `Contributor` + `User Access Administrator` | Provisions resources and assigns RBAC |
| Hub RG (if central DNS) | `Network Contributor` | Create VNet links |
| Hub PDZ RG | `Private DNS Zone Contributor` | PE A-record registration |
| Subscription (both) | `Reader` | List resources |

## Required CLI extensions

```powershell
az extension add -n azure-firewall
az bicep upgrade
az --version   # need az >= 2.60
```
