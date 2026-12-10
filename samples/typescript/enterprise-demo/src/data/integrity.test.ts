// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { ICON_NAMES } from '../components/Icon';
import { UI } from '../i18n';
import { fillPreset } from '../lib/live';
import { traceIdFor } from '../lib/response';
import { parseRetryAfter } from '../lib/cost';
import { clockSeconds } from '../lib/format';
import { buildTimeline } from '../lib/timeline';
import { CLIENT_IDS, CLIENTS } from './clients';
import { SCENARIOS, scenarioById } from './scenarios';
import { type Endpoint, type L, type Scenario, type SourceKind, type Step } from './types';
import * as WHY from './why';

const isL = (x: unknown): x is L => !!x && typeof x === 'object' && !Array.isArray(x) && Object.keys(x).sort().join(',') === 'en,es';

function bilingualProblems(value: unknown, path = ''): string[] {
  if (isL(value)) {
    const problems: string[] = [];
    for (const lang of ['es', 'en'] as const) {
      if (!value[lang].trim()) problems.push(`${path}.${lang}: empty`);
      if (value[lang] !== value[lang].trim()) problems.push(`${path}.${lang}: extra whitespace`);
    }
    return problems;
  }
  if (Array.isArray(value)) return value.flatMap((v, i) => bilingualProblems(v, `${path}[${i}]`));
  if (value && typeof value === 'object') return Object.entries(value).flatMap(([k, v]) => bilingualProblems(v, path ? `${path}.${k}` : k));
  return [];
}

type AnswerStep = Extract<Step, { kind: 'answer' }>;
type KbStep = Extract<Step, { kind: 'kb' }>;
const kbResults = (scenario: Scenario): string[] =>
  scenario.variants.webiq.steps.filter((step): step is KbStep => step.kind === 'kb').flatMap((step) => step.results);
const answerOf = (scenario: Scenario): AnswerStep => scenario.variants.webiq.steps.find((step): step is AnswerStep => step.kind === 'answer')!;

const FIELDS: Record<Endpoint, string[]> = {
  web: ['query', 'maxResults', 'language', 'region', 'location', 'contentFormat', 'maxLength', 'safeSearch'],
  news: ['query', 'maxResults', 'language', 'region', 'location', 'contentFormat', 'maxLength'],
  videos: ['query', 'maxResults', 'language', 'region', 'enablePlaylist', 'freshness', 'embeddable', 'resolution', 'safeSearch', 'duration'],
  images: ['query', 'maxResults', 'language', 'region', 'aspectRatio', 'color', 'safeSearch', 'imageSize', 'watermarkFree', 'maxHeight', 'minHeight', 'maxWidth', 'minWidth'],
  browse: ['url', 'maxLength', 'liveCrawl', 'includeWebLinks', 'renderDynamicPages', 'includeImageLinks', 'language', 'region', 'contentFormat'],
  auto: ['query', 'language', 'region', 'mode', 'maxResponseLength', 'location', 'responseFilter'],
};
const RESULT_KINDS: Record<Endpoint, SourceKind[]> = {
  web: ['web'],
  news: ['news'],
  images: ['image'],
  videos: ['video'],
  browse: ['page'],
  auto: ['weather', 'timezone', 'web', 'news', 'image', 'video'],
};
const AUTO_FILTERS = ['web', 'news', 'timezone', 'weather', 'images', 'videos'];
const MAX_RESULTS: Partial<Record<Endpoint, number>> = { web: 50, news: 20, videos: 30, images: 30 };

function requestProblems(endpoint: Endpoint, request: Record<string, unknown>): string[] {
  const problems: string[] = [];
  for (const key of Object.keys(request)) if (!FIELDS[endpoint].includes(key)) problems.push(`unknown field ${key}`);
  if (endpoint === 'browse') {
    if (typeof request.url !== 'string' || !/^https:\/\/\S+$/.test(request.url)) problems.push('invalid URL');
  } else if (typeof request.query !== 'string' || !request.query.trim() || request.query.length > 1000) problems.push('invalid query');
  if (endpoint !== 'browse' && endpoint !== 'auto' && 'maxResults' in request) {
    const max = MAX_RESULTS[endpoint] ?? 0;
    if (!Number.isInteger(request.maxResults) || Number(request.maxResults) < 1 || Number(request.maxResults) > max) problems.push('maxResults');
  }
  if ('language' in request && !/^[a-z]{2}$/.test(String(request.language))) problems.push('language');
  if ('region' in request && !/^[A-Z]{2}$/.test(String(request.region))) problems.push('region');
  if ('location' in request && !/^lat:-?\d+(?:\.\d+)?;long:-?\d+(?:\.\d+)?$/.test(String(request.location))) problems.push('location');
  if ('mode' in request && !['lite', 'advanced'].includes(String(request.mode))) problems.push('mode');
  if (endpoint === 'web' || endpoint === 'news') {
    if (request.contentFormat !== 'passage') problems.push('contentFormat');
    if (!Number.isInteger(request.maxLength) || Number(request.maxLength) < 1 || Number(request.maxLength) > 3000) problems.push('maxLength');
  }
  if (endpoint === 'auto' && 'responseFilter' in request) {
    const filter = request.responseFilter;
    if (!Array.isArray(filter) || filter.length === 0 || filter.some((item) => !AUTO_FILTERS.includes(String(item)))) problems.push('responseFilter');
  }
  return problems;
}

describe('bilingual UI and use-case catalog', () => {
  it('keeps interface and positioning copy available in both languages', () => {
    expect(Object.values(UI).every(isL)).toBe(true);
    expect(bilingualProblems({ UI, CLIENTS, WHY })).toEqual([]);
  });

  it('links storage guidance to the official terms and FAQ', () => {
    expect(WHY.NOTES.find((note) => note.title.en === 'What you can store')?.url).toBe('https://www.microsoft.com/en-us/webiq/webiq-legal');
    expect(WHY.NOTES.find((note) => note.title.en === 'Data and compliance')?.url).toBe('https://learn.microsoft.com/en-us/web-iq/resources/faq');
    expect(WHY.DOCS.some((doc) => doc.url === 'https://learn.microsoft.com/en-us/web-iq/resources/pricing')).toBe(true);
  });

  it('contains exactly six numbered, customer-neutral scenarios', () => {
    expect(SCENARIOS.map((scenario) => scenario.num)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(new Set(SCENARIOS.map((scenario) => scenario.id)).size).toBe(6);
    expect([...new Set(SCENARIOS.map((scenario) => scenario.primaryClient))].sort()).toEqual([...CLIENT_IDS].sort());
    for (const scenario of SCENARIOS) {
      expect(scenarioById(scenario.id)).toBe(scenario);
      expect(scenario.variants.webiq.label).toEqual({ es: 'Con Web IQ', en: 'With Web IQ' });
    }
  });
});

describe('scripted scenarios', () => {
  it.each(SCENARIOS.map((scenario) => [scenario.id, scenario] as const))('%s has valid requests, evidence and citations', (_id, scenario) => {
    const steps = scenario.variants.webiq.steps;
    const calls = steps.flatMap((step) => (step.kind === 'calls' ? step.calls : []));
    const sources = new Map(scenario.sources.map((source) => [source.id, source]));
    const returned = new Set([...calls.flatMap((call) => call.results), ...kbResults(scenario)]);
    const citations = scenario.variants.webiq.citations;
    const answer = answerOf(scenario);

    expect(steps[0]?.kind).toBe('user');
    expect(new Set(calls.map((call) => call.endpoint))).toEqual(new Set(scenario.endpoints));
    expect(new Set(calls.map((call) => call.id)).size).toBe(calls.length);
    expect(new Set(citations).size).toBe(citations.length);
    expect(new Set(citations)).toEqual(new Set([...answer.text.es.matchAll(/\[(\d+)\]/g)].map((match) => citations[Number(match[1]) - 1])));

    for (const call of calls) {
      expect(requestProblems(call.endpoint, call.request), call.id).toEqual([]);
      expect(call.latencyMs, call.id).toBeGreaterThan(0);
      for (const id of call.results) expect(RESULT_KINDS[call.endpoint], `${call.id} → ${id}`).toContain(sources.get(id)?.kind);
      if (call.status !== 202) expect(call.results.length, call.id).toBeGreaterThan(0);
      if (call.endpoint === 'browse' && call.status !== 202) expect(call.results.map((id) => sources.get(id)?.url)).toEqual([call.request.url]);
    }
    for (const id of citations) {
      expect(sources.has(id), id).toBe(true);
      expect(returned.has(id), id).toBe(true);
    }
    for (const id of sources.keys()) expect(returned.has(id), id).toBe(true);

    const timeline = buildTimeline(scenario, 'webiq');
    expect(timeline.steps.map((item) => item.step)).toEqual(steps);
    expect(timeline.total).toBeLessThan(60_000);
    for (const call of calls) {
      if (call.status === 202) expect(parseRetryAfter(call.retryAfter)).toBeGreaterThan(0);
    }

    const artifact = answer.artifact;
    expect(artifact).toBeDefined();
    if (artifact?.kind === 'cards') for (const card of artifact.cards) expect(ICON_NAMES).toContain(card.icon);
    if (artifact?.kind === 'scorecard') {
      expect(artifact.trail.map((item) => item.traceId)).toEqual(calls.map((call) => traceIdFor(`${scenario.id}:${call.id}`)));
    }
    if (artifact?.kind === 'timeline') {
      for (const item of artifact.items) expect(item.time).toMatch(/^\d{2}:\d{2}$/);
    }
    if (artifact?.kind === 'table') for (const row of artifact.rows) expect(row).toHaveLength(artifact.columns.length);
    for (const source of scenario.sources) {
      if (source.video) expect(clockSeconds(source.video.moment.end)).toBeLessThanOrEqual(clockSeconds(source.video.length));
      if (source.image) expect(source.image.width * source.image.height).toBeGreaterThan(0);
    }
    for (const preset of scenario.live) {
      const body = fillPreset(preset.body, 'Example');
      expect(requestProblems(preset.endpoint, body), preset.label.en).toEqual([]);
      expect(scenario.endpoints).toContain(preset.endpoint);
      expect(JSON.stringify(body)).not.toMatch(/\.example\b/);
    }
  });

  it.each(SCENARIOS.map((scenario) => [scenario.id, scenario] as const))('%s keeps Foundry IQ documents tied to its Foundry agent', (_id, scenario) => {
    const sources = new Map(scenario.sources.map((source) => [source.id, source]));
    const docs = scenario.sources.filter((source) => source.kind === 'doc').map((source) => source.id);
    const f = scenario.foundry;
    if (!f) {
      expect(docs).toEqual([]);
      expect(kbResults(scenario)).toEqual([]);
      return;
    }
    const user = scenario.variants.webiq.steps[0];
    expect(user.kind === 'user' && user.text).toEqual(f.prompt);
    // The scripted case and the deployed agent use the same reference prompt.
    expect(readFileSync('foundry/run-agent.mjs', 'utf8')).toContain(`'${f.prompt.en}'`);
    expect(f.docs.length).toBeGreaterThan(0);
    for (const id of f.docs) {
      expect(sources.get(id)?.kind, id).toBe('doc');
      expect(sources.get(id)?.url, id).toMatch(/^\/foundry\/[a-z0-9-]+\/\d{2}-[a-z0-9-]+\.md$/);
      expect(readFileSync(`public${sources.get(id)!.url}`, 'utf8'), id).toContain('SYNTHETIC DOCUMENT');
    }
    const kb = scenario.variants.webiq.steps.filter((step): step is KbStep => step.kind === 'kb');
    expect(kb).toHaveLength(1);
    expect(kb[0].knowledgeBase).toBe(f.knowledgeBase);
    expect(new Set(kb[0].results)).toEqual(new Set(f.docs));
    expect([...docs].sort()).toEqual([...f.docs].sort());
  });
});
