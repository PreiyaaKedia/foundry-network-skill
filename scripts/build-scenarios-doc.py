"""Generate Foundry-Network-Scenarios-and-Resolutions.docx.

Sources:
  - HUB-SPOKE-FIREWALL-PLAYBOOK.md
  - foundry-samples-latest/STANDARD-AGENT-SETUP-TALK.md
  - foundry-samples-apim/.../BYO-APIM-GATEWAY-GUIDANCE.md
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, RGBColor, Inches


# ---------- styling helpers ----------

def add_heading(doc: Document, text: str, level: int) -> None:
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)


def add_para(doc: Document, text: str, *, bold: bool = False, italic: bool = False) -> None:
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.size = Pt(11)


def add_code(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.25)
    r = p.add_run(text)
    r.font.name = "Consolas"
    r.font.size = Pt(9)
    # shade background
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), "F4F4F4")
    pPr.append(shd)


def add_bullets(doc: Document, items: list[str]) -> None:
    for it in items:
        p = doc.add_paragraph(it, style="List Bullet")
        for r in p.runs:
            r.font.size = Pt(11)


def add_table(doc: Document, headers: list[str], rows: list[list[str]]) -> None:
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Light Grid Accent 1"
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
        run.font.size = Pt(10)
    for r, row in enumerate(rows, start=1):
        for c, val in enumerate(row):
            cell = tbl.rows[r].cells[c]
            cell.text = ""
            run = cell.paragraphs[0].add_run(val)
            run.font.size = Pt(10)
    doc.add_paragraph()


def add_scenario(
    doc: Document,
    *,
    num: int,
    title: str,
    persona: str,
    symptom: str,
    root_cause: str,
    resolution_steps: list[str],
    commands: list[tuple[str, str]] | None = None,
    refs: list[str] | None = None,
) -> None:
    add_heading(doc, f"Scenario {num}. {title}", level=2)
    add_para(doc, f"Who hits this: {persona}", italic=True)

    add_heading(doc, "Symptom", level=3)
    add_para(doc, symptom)

    add_heading(doc, "Root cause", level=3)
    add_para(doc, root_cause)

    add_heading(doc, "Resolution", level=3)
    add_bullets(doc, resolution_steps)

    if commands:
        add_heading(doc, "Commands", level=3)
        for label, code in commands:
            add_para(doc, label, bold=True)
            add_code(doc, code)

    if refs:
        add_heading(doc, "See also", level=3)
        add_bullets(doc, refs)

    doc.add_paragraph()


# ---------- document build ----------

doc = Document()

# Set base font
style = doc.styles["Normal"]
style.font.name = "Segoe UI"
style.font.size = Pt(11)

# ---- Cover ----
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
tr = title.add_run("Azure AI Foundry — Standard Agent Setup\nPrivate Network Scenarios & Resolutions")
tr.bold = True
tr.font.size = Pt(22)
tr.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)

sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
sr = sub.add_run(
    "Field playbook for BYO-VNet integration, hub-and-spoke with Azure Firewall,\n"
    "cross-subscription Private DNS, APIM as model gateway, capability host lifecycle"
)
sr.italic = True
sr.font.size = Pt(12)

doc.add_paragraph()
meta = doc.add_paragraph()
meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
meta.add_run("Companion to the foundry-network skill (.agents/skills/foundry-network/)").italic = True

doc.add_page_break()

# ---- TOC-ish overview ----
add_heading(doc, "How to use this document", level=1)
add_para(
    doc,
    "Each scenario follows the same shape: Symptom → Root cause → Resolution steps → Commands. "
    "Find your symptom in the index table below, jump to the scenario, and follow the steps in order. "
    "Cross-references point to deeper material in the foundry-network skill references."
)

add_heading(doc, "Symptom index", level=2)
add_table(
    doc,
    ["#", "Symptom", "Scenario"],
    [
        ["1", "Deploy fails: 'Subnet already in use' / 'CapabilityHost creation failed'", "Capability host orphaned"],
        ["2", "Cognitive Services account deleted from portal — caphost still alive", "Soft-deleted account blocks subnet"],
        ["3", "Redeployed to a new RG in same region — still fails", "Same agent subnet, same conflict"],
        ["4", "Bicep deploy: 'InvalidPrivateDnsZoneIds'", "Central / cross-sub Private DNS"],
        ["5", "nslookup from VM returns a public IP", "PDZ VNet link missing or NIC DNS override"],
        ["6", "Agents tab empty in portal from laptop", "publicNetworkAccess=Disabled by design"],
        ["7", "Agent create returns 503 service_unavailable", "Caphost can't reach a dependency"],
        ["8", "Agent inference returns 'model not found'", "APIM dynamic discovery misconfigured"],
        ["9", "APIM /deployments returns 200 but Foundry shows no models", "Response shape doesn't match deploymentProvider"],
        ["10", "401 Unauthorized on inference with ProjectManagedIdentity", "APIM 'Subscription required' / token audience"],
        ["11", "Foundry portal can't create APIM connection (Internal-VNet APIM)", "Portal UI gap — go programmatic"],
        ["12", "APIM connection vanished after deleting a project", "Project-scoped connection"],
        ["13", "RDP to firewall public IP times out", "DNAT addresses inverted"],
        ["14", "VM has no internet egress after firewall introduction", "UDR sends 0/0 to fw but no allow rule"],
        ["15", "Firewall denies originate from pe-subnet, not just agent subnet", "PE subnet is a source too"],
        ["16", "Test-NetConnection returns wrong IP", "Unquoted IP in PowerShell evaluates as arithmetic"],
        ["17", "AZFW* Kusto tables empty", "Diag setting in legacy AzureDiagnostics mode"],
        ["18", "Storage RBAC over-broad on redeploy; cross-project leak", "Upstream blanket Blob Contributor grant"],
    ],
)

doc.add_page_break()

# ---- Section 1: Lifecycle scenarios ----
add_heading(doc, "Part 1 — Capability host lifecycle & redeploy", level=1)
add_para(
    doc,
    "The capability host (caphost) is the long-lived network resource. Agents and projects are cheap to recreate; "
    "the caphost owns the serviceAssociationLink on the agent subnet. Cleanup must walk bottom-up: "
    "project caphost → project → account caphost → account → PURGE account."
)

add_scenario(
    doc,
    num=1,
    title="Subnet already in use on redeploy",
    persona="Platform engineer redeploying sample-16",
    symptom=(
        "az deployment group create returns: 'Capability host creation failed: "
        "The subnet \".../virtualNetworks/<vnet>/subnets/<agent-subnet>\" is already in use.'"
    ),
    root_cause=(
        "A prior account-level or project-level capability host still owns the serviceAssociationLink on the agent subnet. "
        "Deleting the agent, the project, or even the account from the portal does NOT delete the caphost; "
        "the account-level caphost is the one most people miss."
    ),
    resolution_steps=[
        "Classify state: run 'az cognitiveservices account show' and 'az cognitiveservices account list-deleted' to find out whether the account is live, soft-deleted, or already cleaned up.",
        "If LIVE: list caphosts via REST (sub-resource, not surfaced by 'account show'), delete project caphosts first, then the account caphost.",
        "If SOFT-DELETED: PURGE the account; the caphost and subnet link drop with it.",
        "If both empty: backend cleanup in flight — poll the subnet for up to ~1 hour, then file a support ticket if still stuck.",
        "Verify subnet is reusable: serviceAssociationLinks=[] AND ipConfigurations=[] AND delegations still shows Microsoft.App/environments.",
    ],
    commands=[
        (
            "List account-level capability hosts",
            'az rest --method GET --url \\\n'
            '  "https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.CognitiveServices/accounts/$ACCOUNT/capabilityHosts?api-version=2025-04-01-preview" \\\n'
            '  --query "value[].{name:name, kind:properties.capabilityHostKind, state:properties.provisioningState}" -o table',
        ),
        (
            "List project-level capability hosts",
            'az rest --method GET --url \\\n'
            '  "https://management.azure.com/subscriptions/$SUB/resourceGroups/$RG/providers/Microsoft.CognitiveServices/accounts/$ACCOUNT/projects/<project>/capabilityHosts?api-version=2025-04-01-preview" \\\n'
            '  --query "value[].{name:name, state:properties.provisioningState}" -o table',
        ),
        (
            "Check if the subnet is still locked",
            'az network vnet subnet show --ids "<agent-subnet-resource-id>" \\\n'
            '  --query "serviceAssociationLinks"',
        ),
        (
            "Delete a caphost (account is LIVE)",
            "# Use the helper from the sample folder (bash/curl/jq):\n"
            "chmod +x deleteCapHost.sh && ./deleteCapHost.sh",
        ),
    ],
    refs=[
        "references/05-caphost-and-redeploy.md",
        "scripts/check-caphost.ps1, scripts/cleanup-caphost.ps1",
    ],
)

add_scenario(
    doc,
    num=2,
    title="Soft-deleted account keeps the subnet locked",
    persona="Engineer who deleted the Cognitive Services account from the portal",
    symptom=(
        "Account is gone from the portal, but agent subnet still has a serviceAssociationLink "
        "and the next deploy fails with 'Subnet already in use'."
    ),
    root_cause=(
        "Cognitive Services accounts soft-delete for 48 hours by default. During that window the caphost "
        "and the subnet serviceAssociationLink survive."
    ),
    resolution_steps=[
        "Confirm the account is soft-deleted via 'account list-deleted'. Note its location.",
        "PURGE the account in that location — this drops the caphost and unlinks the subnet.",
        "Verify subnet free within ~20 min (async).",
    ],
    commands=[
        (
            "Find soft-deleted account",
            "az cognitiveservices account list-deleted \\\n"
            "  --query \"[?name=='<account>'].{name:name, location:location, deletionDate:properties.deletionDate}\"",
        ),
        (
            "Purge",
            "az cognitiveservices account purge \\\n"
            "  --location <location-from-list-deleted> \\\n"
            "  --resource-group <rg> --name <account>",
        ),
    ],
    refs=["references/05-caphost-and-redeploy.md (Path B)"],
)

add_scenario(
    doc,
    num=3,
    title="New RG in the same region — still fails",
    persona="Engineer trying to escape a stuck deploy by 'starting over' in a fresh RG",
    symptom="Same 'Subnet already in use' or private-endpoint conflict despite a brand-new resource group.",
    root_cause=(
        "The new caphost provisions PEs for the agent service in the same region; the old caphost's PEs/links "
        "conflict. A new RG only helps if the agent subnet is ALSO new."
    ),
    resolution_steps=[
        "Option A — fully clean the old RG first (Scenario 1), then redeploy in place or in the new RG.",
        "Option B — pick a fresh agent subnet (different /24 delegated to Microsoft.App/environments) or a different region.",
        "Option C — reuse the old RG after cleanup; once the subnet is verified free, redeploy.",
    ],
    refs=["references/05-caphost-and-redeploy.md ('I deployed into a new RG to be safe')"],
)

# ---- Section 2: DNS ----
doc.add_page_break()
add_heading(doc, "Part 2 — Central / Cross-Subscription Private DNS", level=1)

add_scenario(
    doc,
    num=4,
    title="InvalidPrivateDnsZoneIds on Bicep deploy",
    persona="Platform engineer with privatelink.* zones in a hub DNS subscription",
    symptom=(
        "Deployment fails with: 'InvalidPrivateDnsZoneIds — Private Dns Zone group ... has invalid private dns zone ids.'"
    ),
    root_cause=(
        "Upstream sample-16 hard-codes Private DNS zones to the deployment subscription/RG. When zones live in a "
        "different sub or RG (typical hub-and-spoke central DNS), the compiled ARM points at zones that don't exist there."
    ),
    resolution_steps=[
        "Change the 'existingDnsZones' parameter to a per-zone object: { subscriptionId, resourceGroupName }.",
        "In private-endpoint-and-dns.bicep, reference each zone with 'scope: resourceGroup(<sub>, <rg>)'.",
        "Update validate-existing-resources.bicep similarly.",
        "Rebuild ARM ('az bicep build') and redeploy.",
        "If the zone is referenced (not created), the template SKIPS the VNet link — the hub team must own it.",
        "Easier path: use the fork PreiyaaKedia/foundry-standard-agent-central-dns (branch cross-subscription-b).",
    ],
    commands=[
        (
            "Parameter shape (main.bicepparam)",
            "param existingDnsZones = {\n"
            "  'privatelink.services.ai.azure.com':       { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }\n"
            "  'privatelink.openai.azure.com':            { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }\n"
            "  'privatelink.cognitiveservices.azure.com': { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }\n"
            "  'privatelink.search.windows.net':          { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }\n"
            "  'privatelink.blob.core.windows.net':       { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }\n"
            "  'privatelink.documents.azure.com':         { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }\n"
            "  'privatelink.azure-api.net':               { subscriptionId: '<hub-sub>', resourceGroupName: '<hub-rg>' }\n"
            "}",
        ),
        (
            "Cross-scope existing resource (Bicep)",
            "resource z 'Microsoft.Network/privateDnsZones@2024-06-01' existing = {\n"
            "  name: 'privatelink.services.ai.azure.com'\n"
            "  scope: resourceGroup(<sub>, <rg>)\n"
            "}",
        ),
    ],
    refs=["references/03-central-dns-cross-sub.md"],
)

add_scenario(
    doc,
    num=5,
    title="nslookup from VM returns a public IP",
    persona="Engineer running smoke test after a 'successful' deploy",
    symptom="nslookup <account>.services.ai.azure.com returns 20.x.x.x (public) instead of 10.x/192.168.x (PE).",
    root_cause=(
        "Either (a) the Private DNS zone has no VNet link to the spoke VNet (most common in hub-and-spoke), or "
        "(b) the VM NIC has a custom DNS server set, overriding the VNet DNS."
    ),
    resolution_steps=[
        "Verify each privatelink.* zone has a VNet link to BOTH the hub and spoke VNets (registration-enabled false).",
        "Clear NIC-level DNS so the VNet DNS setting takes effect.",
        "In hub-and-spoke with firewall, spoke VNet DNS must be the firewall private IP (DNS proxy ON).",
    ],
    commands=[
        (
            "Create dual VNet links for all 7 zones",
            "scripts/create-private-dns-zones.ps1 \\\n"
            "  -HubSub <s> -HubRg <rg> -HubVnet vnet-hub \\\n"
            "  -SpokeSub <s> -SpokeRg <rg> -SpokeVnet agent-vnet-test",
        ),
        (
            "Point spoke VNet DNS at firewall",
            "az network vnet update -g <spoke-rg> -n <spoke-vnet> --dns-servers <fw-private-ip>",
        ),
    ],
    refs=["references/03-central-dns-cross-sub.md", "references/06-pre-flight-checklist.md §4"],
)

add_scenario(
    doc,
    num=6,
    title="Agents tab empty in Foundry portal (from laptop)",
    persona="Engineer opening the portal from outside the VNet",
    symptom="Models tab works; Agents tab is blank or fails to create.",
    root_cause=(
        "The Foundry account has publicNetworkAccess=Disabled (correct for private setup). The data plane "
        "(Agents) is unreachable from public networks; the control plane (Models) works from anywhere."
    ),
    resolution_steps=[
        "Open the portal from a browser on a VM inside the spoke VNet (jumpbox via firewall DNAT works).",
        "If still empty from the VM: smoke-test DNS + TCP to the PE, then check NSG/peering/UDR.",
    ],
    refs=["references/06-pre-flight-checklist.md §6"],
)

# ---- Section 3: Firewall + caphost runtime ----
doc.add_page_break()
add_heading(doc, "Part 3 — Hub & Spoke with Azure Firewall", level=1)

add_scenario(
    doc,
    num=7,
    title="Agent create returns 503 service_unavailable",
    persona="Engineer running the first agent create after introducing a firewall",
    symptom=(
        "POST /agents returns 503 with body 'service_unavailable'. The caphost provisioned successfully; "
        "the agent itself is the failure point."
    ),
    root_cause=(
        "The caphost can't reach one of its runtime dependencies through the firewall. The most common gaps: "
        "MCR (image pull), Entra regional CDNs, MSI (*.identity.azure.net), or Foundry-managed storage. "
        "Often compounded by forgetting that the PE subnet is also an egress source."
    ),
    resolution_steps=[
        "Query firewall deny logs (Kusto §B.2) to see the actual denied FQDNs and source subnets.",
        "Update the firewall application rule collection to allow those FQDNs from the right source subnets.",
        "Crucially, add the PE subnet (e.g. 192.168.1.0/24) as a source — the caphost attaches NICs into PE subnet for managed storage.",
        "Apply the known-good FQDN allow-list (assets/firewall-apprules.json) as the starting point, then iterate.",
    ],
    commands=[
        (
            "Distinct denied FQDNs (Kusto)",
            "AzureDiagnostics\n"
            "| where TimeGenerated > ago(1h)\n"
            "| where ResourceType == 'AZUREFIREWALLS'\n"
            "| where Category == 'AzureFirewallApplicationRule'\n"
            "| where msg_s contains 'Deny'\n"
            "| extend Source = extract(@'from ([\\d\\.]+):', 1, msg_s),\n"
            "         Fqdn   = extract(@'to ([^:\\s]+):', 1, msg_s)\n"
            "| summarize Hits = count() by Source, Fqdn\n"
            "| order by Hits desc",
        ),
        (
            "PUT updated app rule collection",
            "$rcgUrl = \"https://management.azure.com/subscriptions/$hubSub/resourceGroups/$hubRg/providers/Microsoft.Network/firewallPolicies/$policyName/ruleCollectionGroups/DefaultApplicationRuleCollectionGroup?api-version=2023-09-01\"\n"
            "az rest --method PUT --url $rcgUrl --body \"@firewall-apprules.json\" --headers \"Content-Type=application/json\"",
        ),
    ],
    refs=[
        "references/07-troubleshooting-matrix.md §B",
        "references/08-firewall-fqdn-allowlist.md",
        "assets/firewall-apprules.json",
    ],
)

add_scenario(
    doc,
    num=13,
    title="RDP to firewall public IP times out (DNAT)",
    persona="Engineer connecting to jumpbox via firewall instead of VM public IP",
    symptom="mstsc to firewall public IP hangs; connection times out.",
    root_cause=(
        "Two common DNAT mistakes: (a) destinationAddresses set to the firewall PRIVATE IP — packets never match; "
        "(b) translatedAddress set to the VM PUBLIC IP — packets hairpin to the internet. PowerShell variable "
        "$fwPip = 20.x.x.x without quotes evaluates as arithmetic and silently produces a garbage IP."
    ),
    resolution_steps=[
        "DNAT destinationAddresses MUST be the firewall PUBLIC IP.",
        "DNAT translatedAddress MUST be the VM PRIVATE IP.",
        "Always QUOTE IP strings in PowerShell: $fwPip = \"20.219.74.55\".",
        "Add NSG inbound rule on the VM subnet allowing TCP/3389 from the AzureFirewallSubnet CIDR (10.0.1.0/26) — after DNAT the firewall is the source.",
    ],
    commands=[
        (
            "NSG allow from AzureFirewallSubnet",
            "az network nsg rule create -g <spoke-rg> --nsg-name <nsg> -n allow-rdp-from-firewall \\\n"
            "  --priority 2010 --direction Inbound --access Allow --protocol Tcp \\\n"
            "  --source-address-prefixes 10.0.1.0/26 --source-port-ranges '*' \\\n"
            "  --destination-address-prefixes '*' --destination-port-ranges 3389",
        ),
    ],
    refs=["references/02-hub-spoke-firewall.md Step 10", "assets/firewall-dnat.json"],
)

add_scenario(
    doc,
    num=14,
    title="VM has no internet egress after firewall introduction",
    persona="Engineer who applied UDR 0/0 → firewall on every spoke subnet",
    symptom="Jumpbox browser cannot reach the public internet; Foundry portal won't open from the VM.",
    root_cause=(
        "UDR forces all egress through the firewall, but the firewall has no allow rule for the VM subnet to "
        "general internet — default behaviour is deny."
    ),
    resolution_steps=[
        "Add an application rule with sourceAddresses = jumpbox subnet CIDR only, targetFqdns = '*', protocols 80/443.",
        "Keep the rule clearly named ('vm-internet-poc') so it can be deleted later to lock the VM down.",
    ],
    refs=["references/02-hub-spoke-firewall.md Step 11"],
)

add_scenario(
    doc,
    num=15,
    title="Firewall denies originate from pe-subnet, not just agent subnet",
    persona="Engineer building the FQDN allow-list",
    symptom="Allow-list lists agent subnet as source; agents still fail with 503; deny logs show source 192.168.1.x (PE subnet).",
    root_cause=(
        "The PE subnet is not just a destination — Foundry caphost attaches NICs into it to reach Foundry-managed "
        "storage and emit Geneva telemetry. Forgetting this is the #1 cause of stuck 503s."
    ),
    resolution_steps=[
        "Add the PE subnet CIDR to the sourceAddresses array of every applicable application rule (aiservices-data, entra, management, geneva-monitoring, container-registry).",
        "Re-PUT the rule collection group and retry the agent create.",
    ],
    refs=["references/08-firewall-fqdn-allowlist.md"],
)

add_scenario(
    doc,
    num=16,
    title="Test-NetConnection returns the wrong IP",
    persona="Engineer pasting IPs around in PowerShell",
    symptom="Test-NetConnection or DNAT references an IP like '20.219.74.55' but reaches a different address entirely.",
    root_cause="PowerShell evaluated '$fwPip = 20.219.74.55' as arithmetic instead of a string, producing garbage.",
    resolution_steps=[
        "Always wrap literal IPs in quotes: $fwPip = \"20.219.74.55\".",
        "Prefer pulling IPs from az queries directly into variables (no copy-paste).",
    ],
)

add_scenario(
    doc,
    num=17,
    title="AZFW* Kusto tables are empty",
    persona="Engineer building firewall deny dashboards",
    symptom="AZFWApplicationRule / AZFWNetworkRule / AZFWNatRule / AZFWDnsQuery tables show no rows.",
    root_cause="Firewall diagnostic settings are in legacy 'AzureDiagnostics' mode; resource-specific tables only populate when 'export-to-resource-specific' is enabled.",
    resolution_steps=[
        "Either recreate the diagnostic setting with --export-to-resource-specific true,",
        "Or query the legacy AzureDiagnostics table directly (Category == 'AzureFirewallApplicationRule', msg_s contains 'Deny').",
    ],
    refs=["references/07-troubleshooting-matrix.md §B"],
)

# ---- Section 4: APIM gateway ----
doc.add_page_break()
add_heading(doc, "Part 4 — APIM as AI / Model Gateway", level=1)

add_scenario(
    doc,
    num=11,
    title="Foundry portal can't create APIM connection (Internal-VNet APIM)",
    persona="Engineer wiring an Internal-VNet APIM in front of Foundry",
    symptom=(
        "Portal silently picks a public endpoint, fails to validate the connection, or creates a connection "
        "whose agents can't reach the gateway."
    ),
    root_cause="Foundry portal UI does not support APIM StandardV2 with Internal VNet mode. All three steps (connection, agent create, inference) must be done programmatically.",
    resolution_steps=[
        "Deploy the APIM connection via connection-apim.bicep with a matching sample parameter file.",
        "Create the agent via the Foundry projects REST API.",
        "Run inference via the Foundry /openai/v1/responses endpoint.",
        "Note: the Authorization header value MUST be 'Bearer $token' — pasting the raw token returns 401.",
    ],
    commands=[
        (
            "Create prompt agent (REST)",
            '$token = (az account get-access-token --resource "https://ai.azure.com" --query accessToken -o tsv)\n'
            '$body = @{\n'
            '  name = "PromptAgentApimDynamic"\n'
            '  definition = @{\n'
            '    kind = "prompt"\n'
            '    model = "<apim-connection-name>/<deployment-name>"\n'
            '    instructions = "You are a helpful assistant"\n'
            '  }\n'
            '} | ConvertTo-Json -Depth 5\n'
            'Invoke-RestMethod -Method Post `\n'
            '  -Uri "https://<account>.services.ai.azure.com/api/projects/<project>/agents?api-version=v1" `\n'
            '  -Headers @{ "Authorization" = "Bearer $token"; "Content-Type" = "application/json" } `\n'
            '  -Body $body',
        ),
    ],
    refs=["references/04-apim-gateway.md Scenario 1"],
)

add_scenario(
    doc,
    num=8,
    title="Agent creates, inference returns 'model not found'",
    persona="Engineer using dynamic model discovery through APIM",
    symptom="Agent creation succeeds; inference fails because the discovered model list is empty.",
    root_cause=(
        "You picked dynamic discovery but either didn't add the /deployments + /deployments/{name} operations in APIM, "
        "or added them at custom paths without declaring those paths via the 'modelDiscovery' metadata block."
    ),
    resolution_steps=[
        "Option A: add the two operations at the default paths (/deployments and /deployments/{deploymentName}) and attach the rewrite policies — no metadata needed.",
        "Option B: keep custom paths and declare them in modelDiscovery { listModelsEndpoint, getModelEndpoint, deploymentProvider }.",
        "deploymentProvider must be exactly 'AzureOpenAI' or 'OpenAI'.",
        "Validate using test_apim_connection.py — it exercises the same code path Foundry uses.",
    ],
    commands=[
        (
            "APIM operation policy — List Deployments (AOAI behind APIM)",
            '<policies>\n'
            '  <inbound>\n'
            '    <authentication-managed-identity resource="https://management.azure.com/" />\n'
            '    <rewrite-uri template="/deployments?api-version=2023-05-01" copy-unmatched-params="false" />\n'
            '    <set-backend-service base-url="https://management.azure.com/subscriptions/<SUB>/resourceGroups/<RG>/providers/Microsoft.CognitiveServices/accounts/<ACCOUNT>" />\n'
            '  </inbound>\n'
            '  <backend><base /></backend>\n'
            '  <outbound><base /></outbound>\n'
            '  <on-error><base /></on-error>\n'
            '</policies>',
        ),
    ],
    refs=["references/04-apim-gateway.md Scenario 2"],
)

add_scenario(
    doc,
    num=9,
    title="APIM /deployments returns 200, Foundry still says 'no models'",
    persona="Engineer who got past Scenario 8 but still has an empty model list",
    symptom="APIM trace shows 200 for /deployments; Foundry connection still shows zero models.",
    root_cause=(
        "Response payload shape does not match the deploymentProvider Foundry expects. Foundry parses STRICTLY "
        "by one of two shapes."
    ),
    resolution_steps=[
        "For deploymentProvider='AzureOpenAI': List returns { value: [ { name, properties: { model: { format, name, version } } } ] }. Get returns a single object of the same shape.",
        "For deploymentProvider='OpenAI': List returns { data: [ { id, object, created, owned_by } ] }. id doubles as both deployment name and model name.",
        "properties.model.format values: 'OpenAI' (incl. OpenAI-compatible endpoints like Gemini's), 'Anthropic' (Anthropic /message only), 'NonOpenAI' (everything else).",
    ],
    commands=[
        (
            "Expected List Deployments (AzureOpenAI shape)",
            '{\n'
            '  "value": [\n'
            '    {\n'
            '      "name": "gpt-4o-deployment",\n'
            '      "properties": {\n'
            '        "model": { "format": "OpenAI", "name": "gpt-4o", "version": "2024-11-20" }\n'
            '      }\n'
            '    }\n'
            '  ]\n'
            '}',
        ),
    ],
    refs=["references/04-apim-gateway.md Scenario 3"],
)

add_scenario(
    doc,
    num=10,
    title="401 Unauthorized on inference with ProjectManagedIdentity",
    persona="Engineer using MI-based auth for the Foundry → APIM connection",
    symptom="Agent inference fails 401 even though the token is acquired successfully.",
    root_cause=(
        "Two common causes: (1) APIM API still has 'Subscription required' enabled, so the call is rejected for "
        "missing subscription key; (2) wrong token audience — should be https://cognitiveservices.azure.com."
    ),
    resolution_steps=[
        "Disable 'Subscription required' on the APIM API used for MI auth.",
        "Add validate-azure-ad-token in the inbound policy; optionally pin the token to the project via xms_mirid claim.",
        "Forward the token to the backend with set-backend-service base-url so the backend honours the project identity end-to-end.",
        "If supporting both modes, route on presence of api-key header — key path uses backend-id, MI path validates + forwards.",
    ],
    refs=["references/04-apim-gateway.md Scenario 4"],
)

add_scenario(
    doc,
    num=12,
    title="APIM connection vanished after deleting a project",
    persona="Platform engineer maintaining a shared gateway across multiple Foundry projects",
    symptom=(
        "An APIM connection used by multiple projects disappeared when one project was deleted. "
        "isSharedToAll=true did not save it."
    ),
    root_cause=(
        "Upstream connection-apim.bicep creates a PROJECT-scoped connection. isSharedToAll widens read visibility "
        "but the connection is still OWNED by the project and deleted with it."
    ),
    resolution_steps=[
        "Use the fork's account-scoped connection variant: connectionScope = 'account' + accountResourceId.",
        "Result: connection lives at Microsoft.CognitiveServices/accounts/<account>/connections/<name>, survives project deletion, visible to all projects by default.",
        "Use project-scoped only for genuinely per-project connections with per-project credentials.",
    ],
    refs=["references/04-apim-gateway.md Scenario 5"],
)

# ---- Section 5: Storage RBAC ----
doc.add_page_break()
add_heading(doc, "Part 5 — Storage RBAC on Redeploy", level=1)

add_scenario(
    doc,
    num=18,
    title="Blob RBAC granted too broadly; cross-project leak on redeploy",
    persona="Platform engineer deploying multiple Foundry projects against the same storage account",
    symptom=(
        "Each redeploy re-grants Storage Blob Data Contributor at the storage account scope. Projects end up "
        "with blanket write across each other's containers; cleanup of one project leaves stale grants behind."
    ),
    root_cause=(
        "Upstream azure-storage-account-role-assignment.bicep grants the project's MI Storage Blob Data Contributor "
        "at the storage account scope with no condition."
    ),
    resolution_steps=[
        "Switch to the fork's blob-storage-container-role-assignments.bicep — Storage Blob Data Owner with an ABAC condition pinning the principal to '<workspaceId>*-azureml-agent' containers.",
        "Redeploys for a different project keyed on (principalId, workspaceId, role, storage) do not re-touch shared RBAC.",
        "Removing a project removes only its scoped grant.",
    ],
    commands=[
        (
            "ABAC condition (Bicep)",
            "var conditionStr = '((!(ActionMatches{...tags/read...})  AND ...) OR (@Resource[...containers:name] StringStartsWithIgnoreCase ''${workspaceId}'' AND @Resource[...containers:name] StringLikeIgnoreCase ''*-azureml-agent''))'",
        ),
    ],
    refs=["STANDARD-AGENT-SETUP-TALK.md §6"],
)

# ---- Appendix ----
doc.add_page_break()
add_heading(doc, "Appendix A — Self-deploy procedure (given a problem statement)", level=1)
add_bullets(
    doc,
    [
        "Interview the user to fill the parameter matrix (references/00-parameters-template.md).",
        "Pre-flight: validate CLI version, extension, RBAC, CIDR overlap (scripts/preflight.ps1).",
        "Provision the hub first (scripts/deploy-hub-firewall.ps1), then PDZs + dual VNet links (scripts/create-private-dns-zones.ps1).",
        "Peer hub ↔ spoke (scripts/peer-hub-spoke.ps1), set spoke VNet DNS to firewall private IP, attach UDR 0/0 → firewall.",
        "Patch sample-16 Bicep for cross-sub DNS if applicable (references/03-central-dns-cross-sub.md).",
        "Deploy sample-16 into the spoke RG.",
        "Smoke-test from a VM in the agent VNet (scripts/smoke-test.ps1).",
        "Apply firewall FQDN rules from assets/firewall-apprules.json; iterate from deny logs.",
        "Create the first agent via REST from the VM (references/04-apim-gateway.md Scenario 1).",
    ],
)

add_heading(doc, "Appendix B — Mental model", level=1)
add_code(
    doc,
    "Foundry Account\n"
    "└── Capability Host (account-level)     ← owns subnet serviceAssociationLink\n"
    "    └── Project\n"
    "        └── Capability Host (project)   ← injects NICs into agent + pe-subnet",
)
add_para(
    doc,
    "Cleanup walks BOTTOM-UP: project caphost → project → account caphost → account → PURGE. "
    "Skipping any level orphans the subnet's serviceAssociationLink."
)

add_heading(doc, "Appendix C — Useful commands cheat sheet", level=1)
add_code(
    doc,
    "# Set context\n"
    "az account set --subscription <SUB_ID>\n\n"
    "# Subnet association link\n"
    "az network vnet subnet show --ids \"<agent-subnet-id>\" --query serviceAssociationLinks\n\n"
    "# Account state\n"
    "az cognitiveservices account show --name <a> -g <rg> --query name -o tsv\n"
    "az cognitiveservices account list-deleted --query \"[?name=='<a>']\"\n\n"
    "# Purge\n"
    "az cognitiveservices account purge --location <loc> --resource-group <rg> --name <a>\n\n"
    "# Deploy\n"
    "az deployment group create -g <rg> --name \"deploy-$(Get-Date -Format yyyyMMddHHmmss)\" \\\n"
    "  --template-file main.bicep --parameters main.bicepparam",
)

add_heading(doc, "Appendix D — References (in the foundry-network skill)", level=1)
add_bullets(
    doc,
    [
        "SKILL.md — entry point, decision tree",
        "references/00-parameters-template.md — interview matrix",
        "references/01-byo-vnet-deployment.md — single-spoke sample-16",
        "references/02-hub-spoke-firewall.md — full hub + AzFw playbook (12 steps)",
        "references/03-central-dns-cross-sub.md — cross-sub DNS Bicep patch",
        "references/04-apim-gateway.md — five APIM scenarios",
        "references/05-caphost-and-redeploy.md — caphost lifecycle, Path A/B/C cleanup",
        "references/06-pre-flight-checklist.md — NSG, peering, PDZ, smoke test",
        "references/07-troubleshooting-matrix.md — symptom→fix table + Kusto",
        "references/08-firewall-fqdn-allowlist.md — annotated FQDN groups",
        "assets/firewall-apprules.json — PUT-ready firewall policy",
        "assets/firewall-dnat.json — DNAT template for jumpbox RDP",
        "assets/existing-dns-zones.bicepparam.snippet — cross-sub DNS parameter shape",
        "scripts/preflight.ps1, deploy-hub-firewall.ps1, create-private-dns-zones.ps1, peer-hub-spoke.ps1, check-caphost.ps1, cleanup-caphost.ps1, smoke-test.ps1",
        "Upstream fork: PreiyaaKedia/foundry-standard-agent-central-dns (branch cross-subscription-b)",
    ],
)

out_path = Path(r"c:\Users\priyakedia\projects\foundry-standard-agent-setup\Foundry-Network-Scenarios-and-Resolutions.docx")
doc.save(out_path)
print(f"Wrote: {out_path}")
