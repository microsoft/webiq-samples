// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

export type Lang = 'es' | 'en';
export type L = { es: string; en: string };
export const l = (es: string, en: string): L => ({ es, en });

export type ClientId = 'energy' | 'hospitality' | 'travel' | 'insurance' | 'public-sector';
export type BrandId = ClientId | 'custom';

export type Variant = 'webiq';

export type Endpoint = 'web' | 'news' | 'images' | 'videos' | 'browse' | 'auto';
export const ENDPOINTS: Endpoint[] = ['web', 'news', 'images', 'videos', 'browse', 'auto'];

/** REST path under https://api.microsoft.ai/v3/. */
export const ENDPOINT_PATH: Record<Endpoint, string> = {
  web: 'search/web',
  news: 'search/news',
  images: 'search/images',
  videos: 'search/videos',
  browse: 'browse',
  auto: 'auto',
};

/** `doc`: internal document retrieved with Foundry IQ (knowledge base), not with Web IQ. */
export type SourceKind = 'web' | 'news' | 'image' | 'video' | 'page' | 'weather' | 'timezone' | 'doc';

export interface Source {
  id: string;
  kind: SourceKind;
  /** Verified real public source (URL and excerpt), not fictional. */
  real?: boolean;
  /** Title in the source's original language. */
  title: string;
  url: string;
  publisher: string;
  /** Original language (es, en, de, it, pt…). */
  language: string;
  /** lastUpdatedAt (ISO 8601). */
  date: string;
  /** crawledAt (ISO 8601) when the source was read with browse. */
  crawledAt?: string;
  /** Excerpt in the original language: at most 200 characters, as required by display terms. */
  excerpt: string;
  /** Audience translation when the source language differs from the demo language. */
  tr?: Partial<L>;
  video?: { length: string; views: number; publishedBy: string; moment: { title: L; start: string; end: string } };
  image?: { width: number; height: number; caption: L };
}

export interface WebIQCall {
  id: string;
  endpoint: Endpoint;
  label: L;
  /** REST request JSON body. */
  request: Record<string, unknown>;
  /** API latency in ms (illustrative value for the scripted demo). */
  latencyMs: number;
  /** IDs of sources shown as results, in order. */
  results: string[];
  /** Total results returned when only a subset is shown. */
  returned?: number;
  status?: 200 | 202;
  retryAfter?: string;
  /** ID of the 202 call being retried. */
  retryOf?: string;
}

export type Tone = 'ok' | 'warn' | 'bad' | 'info' | 'muted';

export interface Cell {
  text: L;
  /** Citation number [n] in the answer. */
  cite?: number;
  tone?: Tone;
}

export interface TimelineItem {
  time: string;
  market: L;
  text: L;
  cite?: number;
  tone?: Tone;
}

export interface HeatCell {
  market: string;
  label: L;
  level: 0 | 1 | 2 | 3;
  note: L;
}

export interface ScoreDim {
  name: L;
  level: 'low' | 'medium' | 'high';
  note: L;
  cite?: number;
}

export interface TrailEntry {
  endpoint: Endpoint;
  target: string;
  traceId: string;
  at: string;
}

export interface InfoCard {
  icon: string;
  title: L;
  text: L;
  cite?: number;
  tone?: Tone;
  media?: string;
}

export type Artifact =
  | { kind: 'table'; title: L; columns: L[]; rows: Cell[][]; note?: L }
  | { kind: 'timeline'; title: L; items: TimelineItem[]; heat: HeatCell[]; actions: L[] }
  | { kind: 'scorecard'; title: L; verdict: { tone: Tone; text: L }; dims: ScoreDim[]; trail: TrailEntry[]; note: L }
  | { kind: 'cards'; title: L; cards: InfoCard[] };

export type Step =
  | { kind: 'user'; id: string; text: L }
  | { kind: 'plan'; id: string; text: L }
  | { kind: 'calls'; id: string; calls: WebIQCall[] }
  | { kind: 'reason'; id: string; text: L }
  /** Foundry IQ retrieval (knowledge_base_retrieve): results are IDs of `doc` sources. */
  | { kind: 'kb'; id: string; label: L; knowledgeBase: string; queries: string[]; results: string[]; latencyMs: number }
  | { kind: 'answer'; id: string; text: L; artifact?: Artifact; flags?: L[] };

export interface ScenarioVariant {
  label: L;
  desc: L;
  steps: Step[];
  /** [n] in the text maps to citations[n-1] (Source IDs). */
  citations: string[];
}

export type Mark = 'yes' | 'partial' | 'no';

export interface LivePreset {
  label: L;
  endpoint: Endpoint;
  /** Request body. "{client}" is replaced with the active client. */
  body: Record<string, unknown>;
}

export interface Scenario {
  id: string;
  num: number;
  icon: string;
  primaryClient: ClientId;
  sector: L;
  title: L;
  tagline: L;
  summary: L;
  /** The obvious business need, in one sentence. */
  need: L;
  clientFit: Record<ClientId, L>;
  endpoints: Endpoint[];
  sources: Source[];
  variants: Record<Variant, ScenarioVariant>;
  live: LivePreset[];
  takeaways: L[];
  /** Real Foundry agent that can run live from the "Live agent" tab. */
  foundry?: FoundryAgent;
}

export interface FoundryAgent {
  /** Default agent name; the server reports the deployed one (FOUNDRY_AGENT). */
  name: string;
  project: string;
  knowledgeBase: string;
  /** Agent MCP tools (server_label). */
  tools: string[];
  prompt: L;
  /** IDs of the `doc` sources indexed in the knowledge base. */
  docs: string[];
  portal: string;
}
