#!/usr/bin/env node
// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

// Creates the Foundry IQ knowledge base for Case 6 in Azure AI Search from the synthetic supplier contracts:
// index -> knowledge source (searchIndex) -> knowledge base (minimal reasoning, no LLM).
// Idempotent. Usage: node foundry/provision-foundry-iq.mjs [--test-only]
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
if (existsSync(join(ROOT, '.env'))) process.loadEnvFile(join(ROOT, '.env'));
const DOCS_DIR = join(ROOT, 'public/foundry/supplier-contracts');
const required = (name) => {
  const value = process.env[name]?.trim();
  if (!value) throw new Error(`Set ${name} before provisioning Foundry IQ.`);
  return value;
};

const PUBLIC_BASE = `${required('DOCS_PUBLIC_BASE').replace(/\/+$/, '')}/foundry/supplier-contracts`;
const SUB = required('AZURE_SUBSCRIPTION_ID');
const RG = required('SEARCH_RESOURCE_GROUP');
const SERVICE = required('SEARCH_SERVICE');
const API = '2026-08-01-preview';
const INDEX = 'idx-supplier-contracts';
const KS = 'ks-supplier-contracts';
const KB = 'kb-supplier-contracts';
const ENDPOINT = `https://${SERVICE}.search.windows.net`;

// Fictional providers (one document per offer).
const PROVIDERS = { '01': 'Contoso Telecom', '02': 'Fabrikam Networks', '03': 'Northwind Communications' };

const key = execFileSync('az', ['search', 'admin-key', 'show', '--subscription', SUB, '-g', RG, '--service-name', SERVICE, '--query', 'primaryKey', '-o', 'tsv'], { encoding: 'utf8' }).trim();

async function call(method, path, body) {
  const res = await fetch(`${ENDPOINT}/${path}${path.includes('?') ? '&' : '?'}api-version=${API}`, {
    method,
    headers: { 'api-key': key, 'content-type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${method} ${path} → ${res.status}: ${text.slice(0, 600)}`);
  return text ? JSON.parse(text) : {};
}

/** One chunk per "## " section; the preamble (title, notice and summary table) is chunk 0. */
export function chunk(file, md) {
  const docId = file.replace(/\.md$/, '');
  const title = md.match(/^# (.+)$/m)?.[1].trim() ?? docId;
  const provider = PROVIDERS[file.slice(0, 2)] ?? 'Logística Meridiana (internal)';
  const parts = md.split(/^(?=## )/m);
  return parts.map((part, i) => {
    const section = i === 0 ? 'Document summary' : part.match(/^## (.+)$/m)[1].trim();
    return {
      id: `${docId}-${String(i).padStart(2, '0')}`,
      doc_id: docId,
      title,
      provider,
      section,
      url: `${PUBLIC_BASE}/${file}`,
      content: `Document: ${title} (SYNTHETIC DOCUMENT, fictional companies)\nSection: ${section}\n\n${part.trim()}`,
    };
  });
}

const indexDef = {
  name: INDEX,
  fields: [
    { name: 'id', type: 'Edm.String', key: true, filterable: true },
    { name: 'doc_id', type: 'Edm.String', filterable: true, facetable: true },
    { name: 'title', type: 'Edm.String', searchable: true, analyzer: 'en.microsoft' },
    { name: 'provider', type: 'Edm.String', searchable: true, filterable: true, facetable: true },
    { name: 'section', type: 'Edm.String', searchable: true, analyzer: 'en.microsoft' },
    { name: 'url', type: 'Edm.String', searchable: false },
    { name: 'content', type: 'Edm.String', searchable: true, analyzer: 'en.microsoft' },
  ],
  semantic: {
    defaultConfiguration: 'default',
    configurations: [
      {
        name: 'default',
        prioritizedFields: {
          titleField: { fieldName: 'title' },
          prioritizedContentFields: [{ fieldName: 'content' }],
          prioritizedKeywordsFields: [{ fieldName: 'provider' }, { fieldName: 'section' }],
        },
      },
    ],
  },
};

const ksDef = {
  name: KS,
  kind: 'searchIndex',
  description: 'Synthetic offers from Contoso Telecom, Fabrikam Networks and Northwind Communications (fictional providers) for Logística Meridiana (fictional company), plus the current comparison and the requirements of the case file.',
  searchIndexParameters: {
    searchIndexName: INDEX,
    semanticConfigurationName: 'default',
    sourceDataFields: [{ name: 'title' }, { name: 'provider' }, { name: 'section' }, { name: 'url' }],
  },
};

const kbDef = {
  name: KB,
  description: 'Logística Meridiana case file PROC-TEL-2026-031 (synthetic): requirements, offers from Contoso, Fabrikam and Northwind, current comparison and incident log.',
  knowledgeSources: [{ name: KS }],
  outputMode: 'extractiveData',
  retrievalReasoningEffort: { kind: 'minimal' },
};

async function provision() {
  await call('PUT', `indexes/${INDEX}`, indexDef);
  const docs = readdirSync(DOCS_DIR)
    .filter((f) => /^\d\d-.+\.md$/.test(f))
    .sort()
    .flatMap((f) => chunk(f, readFileSync(join(DOCS_DIR, f), 'utf8')));
  const up = await call('POST', `indexes/${INDEX}/docs/index`, { value: docs.map((d) => ({ '@search.action': 'mergeOrUpload', ...d })) });
  const failed = up.value.filter((r) => !r.status);
  if (failed.length) throw new Error(`${failed.length} documents failed to upload`);
  console.log(`Index ${INDEX}: ${docs.length} chunks from ${new Set(docs.map((d) => d.doc_id)).size} documents`);
  await call('PUT', `knowledgesources/${KS}`, ksDef);
  console.log(`Knowledge source ${KS} ready`);
  await call('PUT', `knowledgebases/${KB}`, kbDef);
  console.log(`Knowledge base ${KB} ready`);
}

async function test() {
  await new Promise((r) => setTimeout(r, 2500));
  const r = await call('POST', `knowledgebases/${KB}/retrieve`, {
    intents: [{ type: 'semantic', search: 'uncapped CPI price review clause Fabrikam' }],
  });
  const refs = r.references ?? [];
  console.log(`retrieve: ${refs.length} references`);
  for (const ref of refs.slice(0, 3)) console.log(' -', ref.docKey ?? ref.id, ref.sourceData?.title ?? '', ref.sourceData?.section ?? '');
  const mcp = await fetch(`${ENDPOINT}/knowledgebases/${KB}/mcp?api-version=${API}`, {
    method: 'POST',
    headers: { 'api-key': key, 'content-type': 'application/json', accept: 'application/json, text/event-stream' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list' }),
  });
  const body = await mcp.text();
  console.log(`MCP tools/list → ${mcp.status}: ${body.slice(0, 900)}`);
}

if (!process.argv.includes('--test-only')) await provision();
await test();
