// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import type { KeyboardEvent, ReactNode } from 'react';
import type { Scenario, Variant } from '../data/types';
import { useI18n, type UIKey } from '../i18n';
import type { Settings } from '../lib/settings';
import type { Timeline } from '../lib/timeline';
import { ApiTab } from './tabs/ApiTab';
import { EvidenceTab } from './tabs/EvidenceTab';
import { FoundryTab } from './tabs/FoundryTab';
import { LiveTab } from './tabs/LiveTab';

export type TabId = 'evidence' | 'foundry' | 'api' | 'live';
export const TAB_IDS: TabId[] = ['evidence', 'foundry', 'api', 'live'];
const TAB_KEY: Record<TabId, UIKey> = { evidence: 'tabEvidence', foundry: 'tabFoundry', api: 'tabApi', live: 'tabLive' };

/** Source to highlight in Evidence; nonce allows highlighting the same source again. */
export interface SourceFocus {
  id: string;
  nonce: number;
}

/** The live agent tab only appears in scenarios backed by a Foundry agent. */
export const visibleTabs = (scenario?: Scenario): TabId[] => TAB_IDS.filter((id) => id !== 'foundry' || !!scenario?.foundry);

interface Props {
  scenario: Scenario;
  variant: Variant;
  tl: Timeline;
  elapsed: number;
  settings: Settings;
  tab: TabId;
  onTab: (t: TabId) => void;
  focus: SourceFocus | null;
}

export function BottomPanel({ scenario: s, variant: v, tl, elapsed, settings, tab: wanted, onTab, focus }: Props) {
  const { t } = useI18n();
  const tabs = visibleTabs(s);
  const tab = tabs.includes(wanted) ? wanted : 'evidence';

  // Tab navigation with arrows, Home, and End (WAI-ARIA pattern).
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = tabs.indexOf(tab);
    const next =
      e.key === 'ArrowRight' ? tabs[(i + 1) % tabs.length] : e.key === 'ArrowLeft' ? tabs[(i - 1 + tabs.length) % tabs.length] : e.key === 'Home' ? tabs[0] : e.key === 'End' ? tabs[tabs.length - 1] : null;
    if (!next) return;
    e.preventDefault();
    onTab(next);
    e.currentTarget.querySelector<HTMLButtonElement>(`#tab-${next}`)?.focus();
  };

  let body: ReactNode;
  switch (tab) {
    case 'evidence':
      body = <EvidenceTab scenario={s} variant={v} tl={tl} elapsed={elapsed} focus={focus} />;
      break;
    case 'foundry':
      body = <FoundryTab key={s.id} scenario={s} />;
      break;
    case 'api':
      body = <ApiTab key={s.id} scenario={s} />;
      break;
    case 'live':
      body = <LiveTab key={s.id} scenario={s} settings={settings} />;
      break;
  }

  return (
    <section className="detail-panel" aria-label={t('detailPanel')}>
      <div className="tabs" role="tablist" aria-label={t('detailPanel')} onKeyDown={onKey}>
        {tabs.map((id) => (
          <button
            key={id}
            id={`tab-${id}`}
            type="button"
            role="tab"
            aria-selected={tab === id}
            aria-controls="tab-panel"
            tabIndex={tab === id ? 0 : -1}
            className={tab === id ? 'on' : ''}
            onClick={() => onTab(id)}
          >
            {t(TAB_KEY[id])}
          </button>
        ))}
      </div>
      <div className="tab-body" id="tab-panel" role="tabpanel" aria-labelledby={`tab-${tab}`} tabIndex={0}>
        {body}
      </div>
    </section>
  );
}
