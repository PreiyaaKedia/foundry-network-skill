# 04 — APIM as AI / Model Gateway in front of Foundry

When APIM sits in front of Azure OpenAI / Foundry models, several behaviours that work in the direct setup **silently break**. This reference is organized by symptom-driven scenarios.

## Auth + connection essentials

The Foundry → Gateway connection has 5 critical knobs:

| Knob | Values | Default |
|---|---|---|
| `authType` | `ApiKey` \| `ProjectManagedIdentity` | — |
| `target` URL | `https://<apim>.azure-api.net/<api-path>` | — |
| Model discovery | `static` (in connection metadata) \| `dynamic` (APIM endpoints) | — |
| `modelDiscovery.deploymentProvider` | `AzureOpenAI` \| `OpenAI` | `AzureOpenAI` |
| Connection scope | `project` \| `account` (fork only) | `project` |

---

## Scenario 1 — Internal-VNet APIM: portal UI doesn't work, go programmatic

### Symptom

Foundry portal silently picks the wrong endpoint, fails to validate the APIM connection, or creates an agent that cannot reach the gateway.

### Fix — all three steps from code, not portal

1. **Create the APIM connection** by deploying `connection-apim.bicep` with the right `samples/` parameter file.
2. **Create the agent** via REST.
3. **Run inference** via REST.

### REST: create a prompt agent against the APIM connection

```powershell
$token = (az account get-access-token --resource "https://ai.azure.com" --query accessToken -o tsv)

$headers = @{
    "Content-Type"  = "application/json"
    "Authorization" = "Bearer $token"   # MUST be "Bearer $token" — raw $token returns 401
}

$body = @{
    name       = "PromptAgentApimDynamic"
    definition = @{
        kind         = "prompt"
        model        = "apim-foundry-openai-dynamic-v1/gpt-4o"   # <apim-connection-name>/<deployment-name>
        instructions = "You are a helpful assistant"
    }
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
    -Uri "https://<account>.services.ai.azure.com/api/projects/<project>/agents?api-version=v1" `
    -Method Post -Headers $headers -Body $body
```

### REST: run inference

```powershell
$endpoint  = "https://<account>.services.ai.azure.com/api/projects/<project>"
$body = @{
    input           = "Hi"
    agent_reference = @{ name = "PromptAgentApimDynamic"; type = "agent_reference" }
} | ConvertTo-Json -Depth 5

$response = Invoke-RestMethod -Uri "$endpoint/openai/v1/responses" `
    -Method Post -Headers $headers -Body $body

$response.output | Where-Object { $_.type -eq "message" } |
    ForEach-Object { $_.content[0].text }
```

### Where the portal *does* work

- **Static** model discovery (models declared in connection metadata): portal agent creation works *after* the connection is created programmatically.
- Inference against an already-created agent works in the portal.
- **Dynamic** discovery agent create: portal is unreliable. Use REST above.

---

## Scenario 2 — "Agent creates, inference says 'model not found'"

You picked **dynamic** discovery and either (a) didn't add the discovery operations in APIM, or (b) added them but didn't tell Foundry where they live via `modelDiscovery`.

### Fix A — match APIM defaults (no metadata needed)

Add these two operations in APIM at **exactly** the default paths Foundry hits:

| Operation | Method | URL template |
|---|---|---|
| List Deployments | `GET` | `/deployments` |
| Get Deployment By Name | `GET` | `/deployments/{deploymentName}` |

Then attach the rewrite policies below. Foundry's APIM defaults are `listModelsEndpoint=/deployments`, `getModelEndpoint=/deployments/{deploymentName}`, `deploymentProvider=AzureOpenAI`.

### Fix B — custom paths, declared via `modelDiscovery`

```json
{
  "modelDiscovery": {
    "listModelsEndpoint": "/custom/models",
    "getModelEndpoint":   "/custom/models/{deploymentName}",
    "deploymentProvider": "AzureOpenAI"
  }
}
```

`deploymentProvider` must be exactly `"AzureOpenAI"` or `"OpenAI"` — see Scenario 3 for the shape contract.

### Required APIM rewrite policy (Azure OpenAI / Foundry behind APIM)

Forwards Foundry's `/deployments*` to the **Azure Resource Manager** management plane, authenticated with APIM's managed identity.

**List Deployments:**
```xml
<policies>
  <inbound>
    <authentication-managed-identity resource="https://management.azure.com/" />
    <rewrite-uri template="/deployments?api-version=2023-05-01" copy-unmatched-params="false" />
    <set-backend-service base-url="https://management.azure.com/subscriptions/<SUB>/resourceGroups/<RG>/providers/Microsoft.CognitiveServices/accounts/<ACCOUNT>" />
  </inbound>
  <backend><base /></backend>
  <outbound><base /></outbound>
  <on-error><base /></on-error>
</policies>
```

**Get Deployment By Name:** identical, but with `<rewrite-uri template="/deployments/{deploymentName}?api-version=2023-05-01" copy-unmatched-params="false" />`.

> These sample policies are explicit to Azure OpenAI / Azure AI behind APIM. **Any other backend** (custom inference, third-party gateway) needs equivalent policies that produce the response shape in Scenario 3.

---

## Scenario 3 — "Discovery returns 200 but Foundry still says 'no models'"

The response shape doesn't match `deploymentProvider`. Foundry parses **strictly** by these two shapes.

### 3a — `deploymentProvider = "AzureOpenAI"` (default)

**List Deployments** — must return `value` array; each item has top-level `name` and nested `properties.model`:

```json
{
  "value": [{
    "name": "gpt-4o-deployment",
    "properties": {
      "model": { "format": "OpenAI", "name": "gpt-4o", "version": "2024-11-20" }
    }
  }]
}
```

**Get Deployment by Name** — same shape but single object (no array wrapper).

Invariants:

- `value` (list) vs single object (get-by-name) — distinguished by endpoint, **not** wrapping.
- Deployment **name** at top; **model** name/version/format under `properties.model`. Separate concepts.
- `properties.model.format`:
  - `OpenAI` — OpenAI, Azure OpenAI, Foundry, or any OpenAI-API-compatible (incl. Gemini's OpenAI-compatible endpoint).
  - `Anthropic` — Anthropic's `/message` API only. Use `OpenAI` for Anthropic's OpenAI-compatible `/chat/completions`.
  - `NonOpenAI` — everything else.

### 3b — `deploymentProvider = "OpenAI"`

**List Models** — `data` array of OpenAI-style model objects; `id` doubles as both deployment name and model name:

```json
{ "data": [
  { "id": "gpt-4o", "object": "model", "created": 1687882411, "owned_by": "openai" }
]}
```

### Validate before wiring Foundry

```bash
python3 test_apim_connection.py \
  --params samples/parameters-dynamic-discovery.json \
  --api-key <APIM_SUB_KEY> \
  --deployment-name <DEP> \
  --target-url https://<apim>.azure-api.net/<api-path>
```

The script runs list + get + chat-completions through APIM with Foundry's exact code path.

---

## Scenario 4 — Authentication: MI vs API key

Two distinct auth layers people conflate:

| Layer | Foundry → APIM | APIM → Backend |
|---|---|---|
| Controlled by | Connection `authType` | APIM policies |
| Options | `ApiKey` (subscription key) \| `ProjectManagedIdentity` (Entra token) | `authentication-managed-identity` or `backend-id` |

### API key path (`authType = "ApiKey"`)

- Foundry sends the APIM subscription key in `api-key` header by default. To use a different header / format (`x-api-key`, `Bearer {api_key}`), set `authConfig` metadata.
- APIM side: `set-backend-service backend-id="..."` so APIM uses its own MI to call backend.

### Managed identity path (`authType = "ProjectManagedIdentity"`)

- Foundry sends Entra token (audience `https://cognitiveservices.azure.com`) in `Authorization` header.
- APIM side: `validate-azure-ad-token` **and** disable "Subscription required" on the API so the call isn't rejected for missing subscription key.
- Pin the token to your specific Foundry project by validating the `xms_mirid` claim.
- Forward token to backend with `set-backend-service base-url="https://<account>.openai.azure.com"` so the backend honours the project identity end-to-end.

### Dual-mode (both at once)

Policy can route on presence of subscription key: if present, use `backend-id`; else validate bearer + forward. Avoids maintaining two APIs.

---

## Scenario 5 — Account-scoped vs project-scoped connection

Upstream `connection-apim.bicep` creates a **project-scoped** connection:

```
Microsoft.CognitiveServices/accounts/<account>/projects/<project>/connections/<name>
```

Setting `isSharedToAll=true` widens **read** visibility only — the connection is still **owned** by the project and is deleted when the project is deleted. In shared/multi-project envs this is a footgun.

### Fix — fork's account-scoped variant

Fork [PreiyaaKedia/foundry-standard-agent-central-dns](https://github.com/PreiyaaKedia/foundry-standard-agent-central-dns) adds:

```bicep
@allowed(['project', 'account'])
param connectionScope string = 'project'
param accountResourceId string = ''
```

When `connectionScope = 'account'`:

- Created at `Microsoft.CognitiveServices/accounts/<account>/connections/<name>`
- Owned by the **account**, not any project
- Always visible to all projects (no `isSharedToAll` toggle)
- **Survives project deletion** — only deleted when the account is deleted/purged

Use account-scoped whenever a single APIM gateway is shared across multiple projects or projects are recreated frequently. Use project-scoped only for genuinely per-project connections with per-project credentials.

---

## Quick reference — symptom → scenario

| Symptom | Scenario |
|---|---|
| Portal hangs creating APIM connection on Internal-VNet APIM | 1 |
| Agent creates in portal, inference returns "model not found" | 2 |
| `GET /deployments` returns 200 in APIM trace but Foundry shows no models | 3 |
| `401 Unauthorized` on inference with `ProjectManagedIdentity` | 4 |
| Connection vanished after deleting/redeploying a project | 5 |
