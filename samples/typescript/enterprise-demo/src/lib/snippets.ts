// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import type { Endpoint } from '../data/types';
import { ENDPOINT_PATH } from '../data/types';

export const API_BASE = 'https://api.microsoft.ai/v3';
export const MCP_URL = `${API_BASE}/mcp`;
export type SnippetKind = 'curl' | 'python' | 'ts' | 'mcp';
export const SNIPPET_KINDS: SnippetKind[] = ['curl', 'python', 'ts', 'mcp'];

type Body = Record<string, unknown>;

const SDK_RESOURCE: Record<Exclude<Endpoint, 'auto'>, string> = {
  web: 'web.search',
  news: 'news.search',
  videos: 'videos.search',
  images: 'images.search',
  browse: 'browse.fetch',
};

/** First positional SDK argument: the query or URL. */
const mainArg = (e: Endpoint) => (e === 'browse' ? 'url' : 'query');

// ---------- REST (curl) ----------
export function curlSnippet(endpoint: Endpoint, body: Body): string {
  const json = JSON.stringify(body, null, 2).replace(/'/g, `'\\''`);
  return [
    `curl -sS -X POST "${API_BASE}/${ENDPOINT_PATH[endpoint]}" \\`,
    `  -H "x-apikey: $WEBIQ_API_KEY" \\`,
    `  -H "Content-Type: application/json" \\`,
    `  -d '${json}'`,
  ].join('\n');
}

// ---------- Python ----------
const snake = (k: string) => k.replace(/[A-Z]/g, (m) => `_${m.toLowerCase()}`);

function py(v: unknown, indent = ''): string {
  if (v === null || v === undefined) return 'None';
  if (typeof v === 'boolean') return v ? 'True' : 'False';
  if (typeof v === 'number') return String(v);
  if (typeof v === 'string') return JSON.stringify(v);
  if (Array.isArray(v)) return `[${v.map((x) => py(x, indent)).join(', ')}]`;
  const inner = indent + '    ';
  const entries = Object.entries(v as Body).map(([k, x]) => `${inner}${JSON.stringify(k)}: ${py(x, inner)},`);
  return `{\n${entries.join('\n')}\n${indent}}`;
}

const PY_ENUMS: Record<string, (v: string, e: Endpoint) => string | null> = {
  contentFormat: (v, e) => (e === 'browse' ? `BrowseContentFormat.${v}` : `ContentFormat.${v}`),
  aspectRatio: (v) => `ImageAspectRatio.${v}`,
  imageSize: (v) => `ImageSize.${v}`,
  safeSearch: (v) => `SafeSearch.${v}`,
};

const PY_PRINT: Record<Exclude<Endpoint, 'auto'>, string[]> = {
  web: ['for r in res.webResults or []:', '    print(r.title, r.url)'],
  news: ['for item in res.newsResults or []:', '    print(item.title, "-", item.source)'],
  videos: ['for v in res.videoResults or []:', '    print(v.title, v.length)'],
  images: ['for img in res.imageResults or []:', '    print(img.title, img.url)'],
  browse: ['print(res.content[:200])'],
};

export function pythonSnippet(endpoint: Endpoint, body: Body): string {
  if (endpoint === 'auto') {
    return [
      'import os',
      'import requests',
      '',
      '# /auto (beta) no tiene método en el SDK: llamada REST directa',
      'res = requests.post(',
      `    "${API_BASE}/auto",`,
      '    headers={"x-apikey": os.environ["WEBIQ_API_KEY"]},',
      `    json=${py(body, '    ')},`,
      '    timeout=30,',
      ')',
      'res.raise_for_status()',
      'for r in res.json().get("results", []):',
      '    print(r["evidence"]["type"], r["evidence"]["content"][:200])',
    ].join('\n');
  }
  const enums = new Set<string>();
  const args: string[] = [`    ${py(body[mainArg(endpoint)])},`];
  for (const [k, v] of Object.entries(body)) {
    if (k === mainArg(endpoint)) continue;
    const en = typeof v === 'string' ? PY_ENUMS[k]?.(v, endpoint) : null;
    if (en) enums.add(en.split('.')[0]);
    args.push(`    ${snake(k)}=${en ?? py(v, '    ')},`);
  }
  return [
    'import os',
    'from webiq import WebIQClient',
    ...(enums.size ? [`from webiq.types import ${[...enums].sort().join(', ')}`] : []),
    '',
    'with WebIQClient(api_key=os.environ["WEBIQ_API_KEY"]) as client:',
    `    res = client.${SDK_RESOURCE[endpoint]}(`,
    ...args.map((a) => '    ' + a),
    '    )',
    ...PY_PRINT[endpoint].map((x) => '    ' + x),
  ].join('\n');
}

// ---------- TypeScript ----------
/** Single-quoted TS literal; JSON.stringify already escapes slashes, newlines, and control characters. */
const tsStr = (s: string) => `'${JSON.stringify(s).slice(1, -1).replace(/\\"/g, '"').replace(/'/g, "\\'")}'`;
const ident = /^[A-Za-z_$][\w$]*$/;

function ts(v: unknown, indent = ''): string {
  if (v === null) return 'null';
  if (v === undefined) return 'undefined';
  if (typeof v === 'string') return tsStr(v);
  if (typeof v !== 'object') return String(v);
  if (Array.isArray(v)) return `[${v.map((x) => ts(x, indent)).join(', ')}]`;
  const inner = indent + '  ';
  const entries = Object.entries(v as Body).map(([k, x]) => `${inner}${ident.test(k) ? k : tsStr(k)}: ${ts(x, inner)},`);
  return `{\n${entries.join('\n')}\n${indent}}`;
}

const UPPER = (v: string) => v.replace(/([a-z])([A-Z])/g, '$1_$2').toUpperCase();
const TS_ENUMS: Record<string, (v: string, e: Endpoint) => string> = {
  contentFormat: (v, e) => (e === 'browse' ? `BrowseContentFormat.${UPPER(v)}` : `ContentFormat.${UPPER(v)}`),
  liveCrawl: (v) => `LiveCrawlMode.${UPPER(v)}`,
  safeSearch: (v) => `SafeSearch.${UPPER(v)}`,
  aspectRatio: (v) => `ImageAspectRatio.${UPPER(v)}`,
  imageSize: (v) => `ImageSize.${UPPER(v)}`,
  color: (v) => `ImageColor.${UPPER(v)}`,
  duration: (v) => `VideoDuration.${UPPER(v)}`,
  resolution: (v) => `VideoResolution._${v.toUpperCase()}`,
};

const TS_PRINT: Record<Exclude<Endpoint, 'auto'>, string> = {
  web: 'for (const r of res.webResults ?? []) console.log(r.title, r.url, r.lastUpdatedAt);',
  news: 'for (const n of res.newsResults ?? []) console.log(n.title, n.source, n.lastUpdatedAt);',
  videos: 'for (const v of res.videoResults ?? []) console.log(v.title, v.length, v.moments?.[v.bestMomentIndex ?? 0]?.startTime);',
  images: 'for (const img of res.imageResults ?? []) console.log(img.title, img.url, img.hostPageUrl);',
  browse: 'console.log(res.title, res.crawledAt, res.content?.slice(0, 200));',
};

export function tsSnippet(endpoint: Endpoint, body: Body): string {
  if (endpoint === 'auto') {
    return [
      '// /auto (beta) no tiene método en el SDK: llamada REST directa',
      `const res = await fetch('${API_BASE}/auto', {`,
      "  method: 'POST',",
      "  headers: { 'x-apikey': process.env.WEBIQ_API_KEY!, 'Content-Type': 'application/json' },",
      `  body: JSON.stringify(${ts(body, '  ')}),`,
      '});',
      'const data = await res.json();',
      'for (const r of data.results ?? []) console.log(r.evidence.type, r.evidence.content.slice(0, 200));',
    ].join('\n');
  }
  const enums = new Set<string>(['WebIQClient']);
  const opts: string[] = [];
  for (const [k, v] of Object.entries(body)) {
    if (k === mainArg(endpoint)) continue;
    const en = typeof v === 'string' && TS_ENUMS[k] ? TS_ENUMS[k](v, endpoint) : null;
    if (en) enums.add(en.split('.')[0]);
    opts.push(`  ${k}: ${en ?? ts(v, '  ')},`);
  }
  const first = ts(body[mainArg(endpoint)]);
  return [
    `import { ${[...enums].sort((a, b) => (a === 'WebIQClient' ? -1 : b === 'WebIQClient' ? 1 : a.localeCompare(b))).join(', ')} } from '@microsoft/webiq';`,
    '',
    'const client = new WebIQClient({ apiKey: process.env.WEBIQ_API_KEY });',
    opts.length ? `const res = await client.${SDK_RESOURCE[endpoint]}(${first}, {\n${opts.join('\n')}\n});` : `const res = await client.${SDK_RESOURCE[endpoint]}(${first});`,
    TS_PRINT[endpoint],
    'await client.close();',
  ].join('\n');
}

// ---------- MCP ----------
export function mcpConfig(): string {
  return JSON.stringify(
    { mcpServers: { 'WebIQ-MCP': { url: MCP_URL, type: 'http', headers: { 'x-apikey': '<your-api-key>' } } } },
    null,
    2,
  );
}

export function snippet(kind: Exclude<SnippetKind, 'mcp'>, endpoint: Endpoint, body: Body): string {
  if (kind === 'curl') return curlSnippet(endpoint, body);
  if (kind === 'python') return pythonSnippet(endpoint, body);
  return tsSnippet(endpoint, body);
}
