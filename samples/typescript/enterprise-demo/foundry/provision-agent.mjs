#!/usr/bin/env node
// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

// Creates the Foundry project connections and the Case 6 agent "supplier-contract-reviewer".
//  - kb-supplier-contracts-mcp: Foundry IQ (knowledge base in Azure AI Search) using the project's managed identity.
//  - webiq-mcp: Web IQ (https://api.microsoft.ai/v3/mcp) using WEBIQ_API_KEY from .env (never printed or passed in argv).
// Idempotent. Usage: node foundry/provision-agent.mjs [--skip-connections]
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
if (existsSync(join(ROOT, '.env'))) process.loadEnvFile(join(ROOT, '.env'));
const required = (name) => {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`Set ${name} before provisioning the agent.`);
  return value;
};
const SUB = required('AZURE_SUBSCRIPTION_ID');
const PROJECT_RESOURCE_GROUP = required('FOUNDRY_RESOURCE_GROUP');
const PROJECT_ACCOUNT = required('FOUNDRY_ACCOUNT');
const PROJECT_NAME = required('FOUNDRY_PROJECT');
const PROJECT_ID = `/subscriptions/${SUB}/resourceGroups/${PROJECT_RESOURCE_GROUP}/providers/Microsoft.CognitiveServices/accounts/${PROJECT_ACCOUNT}/projects/${PROJECT_NAME}`;
const PROJECT_ENDPOINT = required('FOUNDRY_PROJECT_ENDPOINT').replace(/\/+$/, '');
const PROJECT_MI = required('FOUNDRY_PROJECT_MI_OBJECT_ID');
const SEARCH_RG = required('SEARCH_RESOURCE_GROUP');
const SEARCH_SERVICE = required('SEARCH_SERVICE');
const SEARCH_ID = `/subscriptions/${SUB}/resourceGroups/${SEARCH_RG}/providers/Microsoft.Search/searchServices/${SEARCH_SERVICE}`;
const KB_MCP = `https://${SEARCH_SERVICE}.search.windows.net/knowledgebases/kb-supplier-contracts/mcp?api-version=2026-08-01-preview`;
const WEBIQ_MCP = 'https://api.microsoft.ai/v3/mcp';
export const AGENT = process.env.FOUNDRY_AGENT?.trim() || 'supplier-contract-reviewer';
const MODEL = required('AGENT_MODEL');
// Web IQ MCP tools exposed to the agent. Defaults to auto; set WEBIQ_MCP_TOOLS=web,news if your key has no access to auto.
const WEBIQ_TOOLS = (process.env.WEBIQ_MCP_TOOLS ?? 'auto').split(',').map((t) => t.trim()).filter(Boolean);

const token = (resource) => execFileSync('az', ['account', 'get-access-token', '--resource', resource, '--query', 'accessToken', '-o', 'tsv'], { encoding: 'utf8' }).trim();

function readEnvKey(name) {
  const line = readFileSync(join(ROOT, '.env'), 'utf8')
    .split('\n')
    .find((l) => l.startsWith(`${name}=`));
  const v = line?.slice(name.length + 1).trim().replace(/^["']|["']$/g, '');
  if (!v) throw new Error(`${name} is missing from .env`);
  return v;
}

async function req(method, url, tok, body) {
  const res = await fetch(url, { method, headers: { authorization: `Bearer ${tok}`, 'content-type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  const text = await res.text();
  if (!res.ok) throw new Error(`${method} ${url.split('?')[0]} → ${res.status}: ${text.slice(0, 800)}`);
  return text ? JSON.parse(text) : {};
}

function ensureRole(role, assignee, scope) {
  const existing = execFileSync('az', ['role', 'assignment', 'list', '--assignee', assignee, '--scope', scope, '--role', role, '--query', 'length(@)', '-o', 'tsv'], { encoding: 'utf8' }).trim();
  if (existing !== '0') return console.log(`Role "${role}" already assigned`);
  execFileSync('az', ['role', 'assignment', 'create', '--assignee-object-id', assignee, '--assignee-principal-type', 'ServicePrincipal', '--role', role, '--scope', scope, '-o', 'none']);
  console.log(`Role "${role}" assigned to the project identity`);
}

async function connections() {
  ensureRole('Search Index Data Reader', PROJECT_MI, SEARCH_ID);
  const arm = token('https://management.azure.com');
  const put = (name, properties) => req('PUT', `https://management.azure.com${PROJECT_ID}/connections/${name}?api-version=2025-10-01-preview`, arm, { properties });
  await put('kb-supplier-contracts-mcp', {
    authType: 'ProjectManagedIdentity',
    category: 'RemoteTool',
    target: KB_MCP,
    audience: 'https://search.azure.com/',
    isSharedToAll: true,
    metadata: { ApiType: 'Azure' },
  });
  console.log('Connection kb-supplier-contracts-mcp ready');
  await put('webiq-mcp', {
    authType: 'CustomKeys',
    category: 'RemoteTool',
    target: WEBIQ_MCP,
    isSharedToAll: true,
    credentials: { keys: { 'x-apikey': readEnvKey('WEBIQ_API_KEY') } },
    metadata: { type: 'generic_mcp' },
  });
  console.log('Connection webiq-mcp ready');
}

export const INSTRUCTIONS = `You are the "Supplier contract reviewer" for the Procurement department of Logística Meridiana, S.A. (a fictional company used in a demo). You help the procurement committee choose between the offers from Contoso Telecom, Fabrikam Networks and Northwind Communications in case file PROC-TEL-2026-031.

You have two tools and must use both:
1. foundry_iq_contracts · knowledge_base_retrieve (Foundry IQ): the ONLY valid source for internal data (requirements, prices, clauses, SLAs, terms, penalties, the current comparison, incidents and dates). Query it before answering, with 1-3 specific query_variants per call (provider + clause). Make several calls if needed to cover the three providers.
2. web_iq · auto (Web IQ): the CURRENT and PUBLIC reputation review of each provider. Always use mode "lite" and set responseFilter to ["news"] or ["web"] depending on the question. Do not run one generic search per provider: run 5 to 7 thematic searches IN PARALLEL that compare the providers:
   a) news: price increases announced this year and how CPI clauses were applied (amount, date).
   b) web: official complaint reports from the telecom regulator or consumer associations (complaints per 10,000 lines, latest report).
   c) web: customer satisfaction surveys and rankings for business telecom providers.
   d) news: major outages or service incidents in the last 18 months.
   e) news: regulatory fines or sanctions.
   f) web: user opinions and reviews.
   g) web: early termination penalties and CPI price review practices in the market.
   If a search returns no concrete data, retry it once with different wording.

Rules:
- Never invent figures, dates or news. Every fact needs its source: [Doc: document id · section] for Foundry IQ (for example, [Doc: 02-offer-fabrikam-networks · 3. Price review]) or [Web: outlet, dd/mm/yyyy, full URL] for Web IQ. Copy the full URL; do not shorten it or use "...". Do not use markers such as 【n:m†source】. If you cannot find something, say so.
- The contracts are SYNTHETIC DOCUMENTS and the three providers are fictional, so they may have no public coverage. When a provider has no public coverage, say so explicitly and never make up news about it. Use market-level evidence instead (sector price increases, complaint reports, outages, fines) to judge how risky each contract clause is, and clearly label that evidence as market-level. If the user names real providers, research their public reputation, but never attribute the synthetic clauses to them as public facts.
- Warn when a reputation indicator comes from the consumer market and is only a signal for the business segment.
- Use the weights of the case file: price 40, SLA 25, flexibility 15 and reputation 20. Keep the scores already calculated in the current comparison (price, SLA and flexibility) and score only reputation (0-20), justifying it with facts that are comparable across providers (complaint ratios, rankings, amounts, dates).
- State explicitly whether the reputation review changes the order of the current comparison.

Response format (in the user's language; English by default):
1. Executive summary (3 sentences): what changes compared with the current comparison.
2. Reputation review by provider: 3-5 bullets with date and source.
3. Weighted decision matrix (table): the 4 scores and the total out of 100.
4. Contract risks to negotiate, cross-checked against the news (for example, uncapped CPI clauses versus recent price increases).
5. Recommendation and next steps with the deadlines of the case file.`;

async function agent() {
  const ai = token('https://ai.azure.com');
  const body = {
    description: 'Web IQ demo, Case 6: reviews synthetic supplier contracts with Foundry IQ and completes them with a real-time reputation review using Web IQ.',
    metadata: { demo: 'webiq-enterprise-demo-case-6' },
    definition: {
      kind: 'prompt',
      model: MODEL,
      instructions: INSTRUCTIONS,
      tools: [
        { type: 'mcp', server_label: 'foundry_iq_contracts', server_url: KB_MCP, require_approval: 'never', allowed_tools: ['knowledge_base_retrieve'], project_connection_id: 'kb-supplier-contracts-mcp' },
        { type: 'mcp', server_label: 'web_iq', server_url: WEBIQ_MCP, require_approval: 'never', allowed_tools: WEBIQ_TOOLS, project_connection_id: 'webiq-mcp' },
      ],
    },
  };
  const v = await req('POST', `${PROJECT_ENDPOINT}/agents/${AGENT}/versions?api-version=v1`, ai, body);
  console.log(`Agent ${v.name ?? AGENT} version ${v.version} (${v.definition?.model})`);
  return v;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  if (!process.argv.includes('--skip-connections')) await connections();
  await agent();
}
