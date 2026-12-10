// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { CLIENTS } from '../data/clients';
import { SCENARIOS } from '../data/scenarios';
import type { BrandId, Lang } from '../data/types';
import { brandColors, THEME_PRESETS, type Settings } from './settings';

/** Main view: a scenario, the live Case 0 playground, Why Web IQ, or the demo guide. */
export type View = { kind: 'scenario'; id: string } | { kind: 'live' } | { kind: 'why' } | { kind: 'guide' };
type PageKind = 'live' | 'why' | 'guide';
const PAGES: PageKind[] = ['live', 'why', 'guide'];
const isPage = (v: unknown): v is PageKind => PAGES.includes(v as PageKind);

/**
 * Validated deep link. Example:
 * ?scenario=2&tab=api&t=end&lang=en&client=hospitality&theme=dark&view=why&settings=open
 * Open the live Case 0 playground with ?scenario=0 or ?view=live.
 * Unrecognized values are ignored (null), and the demo uses saved settings.
 */
export interface DeepLink {
  scenario: string | null;
  /** Validated against the tabs visible at render time. */
  tab: string | null;
  /** Scripted milliseconds or the end. */
  seek: number | 'end' | undefined;
  lang: Lang | null;
  client: BrandId | 'none' | null;
  theme: string | null;
  view: PageKind | null;
  settingsOpen: boolean;
}

/** Scenario number (1-6) or ID. */
function scenarioFrom(v: string | null): string | null {
  if (!v) return null;
  if (/^\d+$/.test(v)) return SCENARIOS[Number(v) - 1]?.id ?? null;
  return SCENARIOS.some((s) => s.id === v) ? v : null;
}

export function parseDeepLink(search: string): DeepLink {
  const p = new URLSearchParams(search);
  const t = p.get('t');
  const lang = p.get('lang');
  const client = p.get('client');
  const scenario = p.get('scenario');
  const view = scenario === '0' || scenario === 'live' ? 'live' : p.get('view');
  const theme = p.get('theme');
  return {
    scenario: scenarioFrom(scenario),
    tab: p.get('tab'),
    seek: t === 'end' ? 'end' : t && Number.isFinite(Number(t)) ? Number(t) : undefined,
    lang: lang === 'es' || lang === 'en' ? lang : null,
    client: client === 'none' || CLIENTS.some((c) => c.id === client) ? (client as BrandId | 'none') : null,
    theme: THEME_PRESETS.some((x) => x.id === theme) ? theme : null,
    view: isPage(view) ? view : null,
    settingsOpen: p.get('settings') === 'open',
  };
}

/** Link language, client, and theme override saved settings (theme takes precedence over client colors). */
export function withDeepLink(s: Settings, link: DeepLink): Settings {
  let out = s;
  if (link.lang) out = { ...out, lang: link.lang };
  if (link.client === 'none') out = { ...out, activeClient: 'none' };
  else if (link.client) out = { ...out, activeClient: link.client, colors: out.applyBrandOnSelect ? brandColors(out, link.client) : out.colors };
  const preset = THEME_PRESETS.find((x) => x.id === link.theme);
  if (preset) out = { ...out, colors: preset.colors };
  return out;
}

/** Initial view: from the link, then the last-opened view, then the first scenario. */
export function startView(link: DeepLink, saved: string | null): View {
  if (link.scenario) return { kind: 'scenario', id: link.scenario };
  if (link.view) return { kind: link.view };
  try {
    const v = JSON.parse(saved ?? 'null') as View | null;
    const kind = v?.kind;
    if (isPage(kind)) return { kind };
    if (v?.kind === 'scenario' && SCENARIOS.some((s) => s.id === v.id)) return { kind: 'scenario', id: v.id };
  } catch {
    /* vista guardada ilegible */
  }
  return { kind: 'scenario', id: SCENARIOS[0].id };
}
