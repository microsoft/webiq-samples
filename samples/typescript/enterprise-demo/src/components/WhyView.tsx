// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { ArrowRight, ExternalLink, Minus, Check, X } from 'lucide-react';
import type { Mark, Scenario } from '../data/types';
import { APPROACHES, CAPABILITIES, CAPABILITIES_NOTE, DOCS, NOTES, POSITIONING } from '../data/why';
import { useI18n, type UIKey } from '../i18n';
import { WEBIQ_PRICE_PER_1K, PRICES_CHECKED, fmtInt, fmtUSD } from '../lib/cost';
import { fmtDate } from '../lib/format';
import { clientName, type Settings } from '../lib/settings';
import { ClientLogo, WebIQMark } from './Brand';
import { EndpointBadge, ScenarioIcon } from './Icon';

const MARK_KEY: Record<Mark, UIKey> = { yes: 'markYes', partial: 'markPartial', no: 'markNo' };
const MARK_ICON = { yes: Check, partial: Minus, no: X } as const;

function MarkIcon({ mark }: { mark: Mark }) {
  const { t } = useI18n();
  const Icon = MARK_ICON[mark];
  return (
    <span className={`mk ${mark}`} title={t(MARK_KEY[mark])}>
      <Icon size={15} strokeWidth={2.6} aria-hidden="true" />
      <span className="visually-hidden">{t(MARK_KEY[mark])}</span>
    </span>
  );
}

interface Props {
  scenarios: Scenario[];
  settings: Settings;
  onOpen: (id: string) => void;
}

export function WhyView({ scenarios, settings, onOpen }: Props) {
  const { tl, lang } = useI18n();
  const es = lang === 'es';
  const client = settings.activeClient;
  const per1k = es ? `/ ${fmtInt(1000, lang)} consultas` : `/ ${fmtInt(1000, lang)} queries`;
  const prices = [
    { value: fmtUSD(WEBIQ_PRICE_PER_1K.web, lang), unit: per1k, label: es ? 'Búsqueda: web, noticias, imágenes y vídeos' : 'Search: web, news, images and videos' },
    { value: fmtUSD(WEBIQ_PRICE_PER_1K.browse, lang), unit: per1k, label: es ? 'browse: lectura de una URL pública' : 'browse: read a public URL' },
    { value: fmtUSD(WEBIQ_PRICE_PER_1K.auto, lang), unit: per1k, label: es ? 'auto: selección automática · advanced: $9 / 1.000' : 'auto: automatic selection · advanced: $9 / 1,000' },
  ];

  return (
    <article className="doc-view why">
      <header className="doc-head">
        <h1>{es ? 'Cuando tu aplicación necesita la web, no solo una respuesta' : 'When your app needs the web, not just an answer'}</h1>
        <p className="lede">{tl(POSITIONING)}</p>
        {client !== 'none' && (
          <p className="doc-client">
            <ClientLogo id={client} settings={settings} height={22} />
            <span>
              {es ? 'Preparado para' : 'Prepared for'} {clientName(settings, client)}
            </span>
          </p>
        )}
      </header>

      <section aria-labelledby="why-cases">
        <h2 id="why-cases">{es ? 'Cinco casos de un vistazo' : 'Five use cases at a glance'}</h2>
        <div className="table-scroll">
          <table className="data cases-table">
            <thead>
              <tr>
                <th scope="col">{es ? 'Caso' : 'Case'}</th>
                <th scope="col">{es ? 'La necesidad' : 'The need'}</th>
                <th scope="col">{es ? 'Qué aporta Web IQ' : 'What Web IQ brings'}</th>
              </tr>
            </thead>
            <tbody>
              {scenarios.map((scenario) => (
                <tr key={scenario.id}>
                  <th scope="row">
                    <button type="button" className="case-link" onClick={() => onOpen(scenario.id)}>
                      <span className="case-num">{scenario.num}</span>
                      <ScenarioIcon name={scenario.icon} size={16} />
                      <span>{tl(scenario.title)}</span>
                      <ArrowRight size={14} aria-hidden="true" className="case-go" />
                    </button>
                  </th>
                  <td>{tl(scenario.need)}</td>
                  <td>
                    <span className="badge-row">
                      {scenario.endpoints.map((endpoint) => (
                        <EndpointBadge key={endpoint} endpoint={endpoint} small />
                      ))}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="why-cmp">
        <h2 id="why-cmp">{es ? 'Qué supone cada enfoque' : 'What each approach involves'}</h2>
        <div className="table-scroll">
          <table className="cmp matrix">
            <thead>
              <tr>
                <td />
                {APPROACHES.map((approach, i) => (
                  <th key={i} scope="col" className={i === 1 ? 'hl-col' : ''}>
                    {i === 1 ? (
                      <span className="cmp-head">
                        <WebIQMark size={15} />
                        {tl(approach)}
                      </span>
                    ) : (
                      tl(approach)
                    )}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {CAPABILITIES.map((row, i) => (
                <tr key={i}>
                  <th scope="row">{tl(row.row)}</th>
                  {row.marks.map((mark, j) => (
                    <td key={j} className={`mark-cell${j === 1 ? ' hl-col' : ''}`}>
                      <MarkIcon mark={mark} />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small">{tl(CAPABILITIES_NOTE)}</p>
      </section>

      <section aria-labelledby="why-price">
        <h2 id="why-price">{es ? 'Precio por uso, sin infraestructura' : 'Pay per use, no infrastructure'}</h2>
        <ul className="price-grid">
          {prices.map((price) => (
            <li key={price.label} className="price-card is-webiq">
              <span className="price-label">{price.label}</span>
              <span className="price-value">{price.value}</span>
              <span className="price-unit">{price.unit}</span>
            </li>
          ))}
        </ul>
        <p className="muted small">
          {es
            ? `Precios de lista en USD consultados el ${fmtDate(PRICES_CHECKED, lang, false)}. auto está en disponibilidad general desde el 17 de noviembre de 2026. Los tokens del modelo se pagan aparte.`
            : `List prices in USD checked on ${fmtDate(PRICES_CHECKED, lang, false)}. auto has been generally available since 17 November 2026. Model tokens are billed separately.`}
        </p>
      </section>

      <section aria-labelledby="why-notes">
        <h2 id="why-notes">{es ? 'Lo que conviene saber antes de empezar' : 'What to know before you start'}</h2>
        <dl className="pillars">
          {NOTES.map((note, i) => (
            <div key={i}>
              <dt>{tl(note.title)}</dt>
              <dd>
                {tl(note.text)}{' '}
                {note.url && note.link && (
                  <a href={note.url} target="_blank" rel="noopener noreferrer">
                    {tl(note.link)}
                  </a>
                )}
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section aria-labelledby="why-docs">
        <h2 id="why-docs">{es ? 'Documentación' : 'Documentation'}</h2>
        <ul className="doc-links">
          {DOCS.map((doc) => (
            <li key={doc.url}>
              <a href={doc.url} target="_blank" rel="noopener noreferrer">
                {tl(doc.label)}
                <ExternalLink size={12} aria-hidden="true" />
              </a>
            </li>
          ))}
        </ul>
      </section>
    </article>
  );
}
