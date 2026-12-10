// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { Info } from 'lucide-react';
import { useState } from 'react';
import type { Scenario } from '../../data/types';
import { useI18n } from '../../i18n';
import { responsePreview } from '../../lib/response';
import { SNIPPET_KINDS, mcpConfig, snippet, type SnippetKind } from '../../lib/snippets';
import { CodeBlock } from '../Copy';
import { EndpointBadge } from '../Icon';

const KIND_LABEL: Record<SnippetKind, string> = { curl: 'curl', python: 'Python', ts: 'TypeScript', mcp: 'MCP' };
const json = (x: unknown) => JSON.stringify(x, null, 2);

export function ApiTab({ scenario: s }: { scenario: Scenario }) {
  const { t, tl, lang } = useI18n();
  const calls = s.variants.webiq.steps.flatMap((step) => (step.kind === 'calls' ? step.calls : []));
  const [callId, setCallId] = useState(calls[0]?.id ?? '');
  const [kind, setKind] = useState<SnippetKind>('curl');

  const call = calls.find((c) => c.id === callId) ?? calls[0];
  if (!call) return null;
  const status = call.status ?? 200;

  return (
    <div className="api-tab">
      <p className="tab-intro">{t('apiIntro')}</p>
      <div className="api-controls">
        <div className="call-picker" role="group" aria-label={t('callPick')}>
          {calls.map((c) => (
            <button key={c.id} type="button" className={`call-pick${c.id === call.id ? ' on' : ''}`} aria-pressed={c.id === call.id} onClick={() => setCallId(c.id)}>
              <EndpointBadge endpoint={c.endpoint} small />
              <span>{tl(c.label)}</span>
              {c.status === 202 && <span className="chip pending">202</span>}
            </button>
          ))}
        </div>
        <div className="segmented small" role="group" aria-label={t('snippetFormat')}>
          {SNIPPET_KINDS.map((k) => (
            <button key={k} type="button" className={kind === k ? 'on' : ''} aria-pressed={kind === k} onClick={() => setKind(k)}>
              {KIND_LABEL[k]}
            </button>
          ))}
        </div>
      </div>

      {kind === 'mcp' ? (
        <div className="api-grid">
          <CodeBlock code={mcpConfig()} lang="json" title={t('mcpTitle')} />
          <div className="api-notes">
            <p>
              <Info size={14} aria-hidden="true" />
              {call.endpoint === 'auto' ? (
                <span>{t('mcpNoAuto')}</span>
              ) : (
                <span>
                  {t('mcpTool')}: <code>{call.endpoint}</code>
                </span>
              )}
            </p>
            <p className="muted">{t('mcpScoped')}</p>
          </div>
        </div>
      ) : (
        <div className="api-grid">
          <CodeBlock code={snippet(kind, call.endpoint, call.request)} lang={kind === 'curl' ? 'bash' : kind} title={t('request')} />
          <div className="api-response">
            <CodeBlock
              code={json(responsePreview(s, call, lang, t('structuredNote')))}
              lang="json"
              title={
                <>
                  {t('responsePreview')} <span className={`http s${status}`}>HTTP {status}</span>
                </>
              }
            />
            <p className="api-note">{status === 202 ? `${t('notReady')} ${call.retryAfter ?? ''}` : t('responseNote')}</p>
          </div>
        </div>
      )}
    </div>
  );
}
