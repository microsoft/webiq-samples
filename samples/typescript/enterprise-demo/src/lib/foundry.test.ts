// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { describe, expect, it } from 'vitest';
import { applyFoundryEvent, newFoundryRun, parseBlocks, parseInline, trimPartial, type DocRef, type FoundryEvent, type Inline } from './foundry';

const DOCS: DocRef[] = [
  { stem: '02-offer-fabrikam-networks', title: 'Offer Fabrikam Networks', href: '/foundry/supplier-contracts/02-offer-fabrikam-networks.md' },
  { stem: '04-current-comparison', title: 'Current comparison', href: '/foundry/supplier-contracts/04-current-comparison.md' },
];

const citesOf = (xs: Inline[]) => xs.filter((x): x is Extract<Inline, { t: 'cite' }> => x.t === 'cite');
const textOf = (xs: Inline[]): string => xs.map((x) => (x.t === 'text' ? x.v : x.t === 'b' ? textOf(x.v) : x.t === 'link' ? x.label : `{${x.label}}`)).join('');

describe('applyFoundryEvent', () => {
  const run = (evs: FoundryEvent[]) => evs.reduce(applyFoundryEvent, newFoundryRun('p'));

  it('fusiona las llamadas a herramientas por id y acumula el texto', () => {
    const r = run([
      { type: 'start', at: 0, agent: 'reviewer' },
      { type: 'meta', at: 10, model: 'test-model' },
      { type: 'tool', id: 't1', at: 100, server: 'foundry_iq_contracts', name: 'knowledge_base_retrieve', status: 'calling', queries: ['precios'] },
      { type: 'tool', id: 't1', at: 900, status: 'completed', count: 3, sources: [{ title: 'Doc' }] },
      { type: 'token', text: 'Hola ' },
      { type: 'token', text: 'mundo' },
      { type: 'done', at: 2000, firstTextMs: 1200, tools: 1, failedTools: 0, inputTokens: 10, outputTokens: 20 },
    ]);
    expect(r.status).toBe('done');
    expect(r.agent).toBe('reviewer');
    expect(r.model).toBe('test-model');
    expect(r.tools).toHaveLength(1);
    expect(r.tools[0]).toMatchObject({ server: 'foundry_iq_contracts', queries: ['precios'], status: 'completed', count: 3, startAt: 100, endAt: 900 });
    expect(r.text).toBe('Hola mundo');
    expect(r.done?.tools).toBe(1);
    expect(r.at).toBe(2000);
  });

  it('un reintento descarta herramientas y texto parcial y cuenta el intento', () => {
    const r = run([
      { type: 'tool', id: 't1', at: 100, status: 'failed', error: 'boom' },
      { type: 'retry', at: 300, attempt: 2, code: 'tool_user_error', message: 'boom' },
      { type: 'tool', id: 't2', at: 400, status: 'calling' },
    ]);
    expect(r.retries).toBe(1);
    expect(r.tools.map((t) => t.id)).toEqual(['t2']);
    expect(r.text).toBe('');
  });

  it('un error cierra la ejecución con su código', () => {
    const r = run([{ type: 'error', code: 'Timeout', message: 'tarde', at: 5 }]);
    expect(r.status).toBe('error');
    expect(r.error).toEqual({ code: 'Timeout', message: 'tarde' });
  });
});

describe('parseBlocks', () => {
  it('los títulos markdown numerados también llevan número', () => {
    expect(parseBlocks('### 3. Weighted decision matrix (out of 100)\n## **4. Riesgos**\n# Fuentes')).toEqual([
      { t: 'h', num: '3', text: 'Weighted decision matrix (out of 100)' },
      { t: 'h', num: '4', text: 'Riesgos' },
      { t: 'h', text: 'Fuentes' },
    ]);
  });

  it('convierte las secciones numeradas en negrita en títulos y respeta listas, citas y tablas', () => {
    const md = [
      '1. **Resumen ejecutivo**',
      '- Fabrikam **sigue** primero.',
      '  - detalle',
      '',
      '**Contoso Telecom**',
      '> Nota del comité',
      '| Operador | Total |',
      '|---|---:|',
      '| Fabrikam | 75,0 |',
      '| Northwind | 71,8 |',
      '---',
      '### Fuentes',
    ].join('\n');
    const b = parseBlocks(md);
    expect(b[0]).toEqual({ t: 'h', num: '1', text: 'Resumen ejecutivo' });
    expect(b[1]).toEqual({ t: 'li', level: 0, marker: '•', text: 'Fabrikam **sigue** primero.' });
    expect(b[2]).toMatchObject({ t: 'li', level: 1 });
    expect(b[3]).toEqual({ t: 'p', text: '**Contoso Telecom**' });
    expect(b[4]).toEqual({ t: 'quote', text: 'Nota del comité' });
    expect(b[5]).toEqual({ t: 'table', head: ['Operador', 'Total'], align: ['l', 'r'], rows: [['Fabrikam', '75,0'], ['Northwind', '71,8']] });
    expect(b[6]).toEqual({ t: 'hr' });
    expect(b[7]).toEqual({ t: 'h', text: 'Fuentes' });
  });

  it('una lista numerada normal sigue siendo lista', () => {
    expect(parseBlocks('2. Revisar el SLA')[0]).toEqual({ t: 'li', level: 0, marker: '2.', text: 'Revisar el SLA' });
  });
});

describe('parseInline', () => {
  it('convierte 【URL】 en fichas web enlazadas con el dominio', () => {
    const xs = parseInline('Mejora clara【https://news.example/ultima-hora/1005671/fabrikam-reduce/】【https://www.reviews.example/x】.', DOCS);
    const c = citesOf(xs);
    expect(c.map((x) => [x.kind, x.label, x.href])).toEqual([
      ['web', 'news.example', 'https://news.example/ultima-hora/1005671/fabrikam-reduce/'],
      ['web', 'reviews.example', 'https://www.reviews.example/x'],
    ]);
    expect(textOf(xs)).toBe('Mejora clara{news.example}{reviews.example}.');
  });

  it('lee [Web: medio, fecha, URL] y no enlaza URL recortadas', () => {
    const c = citesOf(parseInline('x [Web: Telecom Daily, 12/09/2026, https://www.telecomdaily.example/empresas/2026/09/12/fabrikam.html]; y 【Web: Tech Wire, 01/10/2026, https://www.techwire.example/movil/northwind-sube...】', DOCS));
    expect(c[0]).toMatchObject({ kind: 'web', label: 'Telecom Daily', href: 'https://www.telecomdaily.example/empresas/2026/09/12/fabrikam.html' });
    expect(c[0].title).toContain('12/09/2026');
    expect(c[1]).toMatchObject({ kind: 'web', label: 'Tech Wire' });
    expect(c[1].href).toBeUndefined();
  });

  it('enlaza [Doc: id · sección] con el documento sintético, también por id de fragmento', () => {
    const c = citesOf(parseInline('a [Doc: 02-offer-fabrikam-networks · 3. Price review] b 【Doc: 04-current-comparison-05 · 5. Key dates】', DOCS));
    expect(c[0]).toMatchObject({ kind: 'doc', label: '02 · 3. Price review', href: DOCS[0].href });
    expect(c[1]).toMatchObject({ kind: 'doc', label: '04 · 5. Key dates', href: DOCS[1].href });
  });

  it('admite corchetes ASCII dentro de 【】', () => {
    const c = citesOf(parseInline('a【[Web: Business Review, 12/03/2026, https://bizreview.example/x/]】 b【[Doc: 04-current-comparison-03 · Provisional decision matrix] [Web: Consumer Watch, 2026, https://www.consumerwatch.example/a]】', DOCS));
    expect(c.map((x) => [x.kind, x.label, x.href])).toEqual([
      ['web', 'Business Review', 'https://bizreview.example/x/'],
      ['doc', '04 · Provisional decision matrix', DOCS[1].href],
      ['web', 'Consumer Watch', 'https://www.consumerwatch.example/a'],
    ]);
  });

  it('separa varias citas dentro del mismo corchete', () => {
    const c = citesOf(parseInline('【Doc: 04-current-comparison · 2. Matrix; Web: Consumer Watch, 2026, https://www.consumerwatch.example/a】', DOCS));
    expect(c.map((x) => x.kind)).toEqual(['doc', 'web']);
  });

  it('las marcas internas del agente quedan como una sola ficha genérica de Foundry IQ', () => {
    const c = citesOf(parseInline('dato【5:4†source】【5:5†source】 y otro【https://a.es/x】【https://a.es/x】', DOCS));
    expect(c.map((x) => x.label)).toEqual(['Foundry IQ', 'a.es']);
    expect(c[0]).toMatchObject({ kind: 'kb' });
  });

  it('negritas, enlaces markdown y URL sueltas; nunca enlaces http ni javascript', () => {
    const xs = parseInline('**Fabrikam** ver [informe](https://regulator.example/x) y https://www.complaints.example/info. Mal: [a](http://x.com) javascript:alert(1)', DOCS);
    expect(xs[0]).toEqual({ t: 'b', v: [{ t: 'text', v: 'Fabrikam' }] });
    expect(xs).toContainEqual({ t: 'link', href: 'https://regulator.example/x', label: 'informe' });
    expect(citesOf(xs).map((x) => x.href)).toEqual(['https://www.complaints.example/info']);
    expect(textOf(xs)).toContain('{complaints.example}. Mal: a javascript:alert(1)');
  });
});

describe('trimPartial', () => {
  it('oculta una cita, un enlace o una negrita a medio escribir al final', () => {
    expect(trimPartial('Hola【https://news.example/ult')).toBe('Hola');
    expect(trimPartial('Hola [Doc: 02-offer')).toBe('Hola ');
    expect(trimPartial('Hola [informe](https://re')).toBe('Hola ');
    expect(trimPartial('Hola **')).toBe('Hola ');
    expect(trimPartial('Completo【https://a.es】')).toBe('Completo【https://a.es】');
  });
});
