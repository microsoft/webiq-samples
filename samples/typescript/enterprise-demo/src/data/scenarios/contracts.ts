// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { l, type Scenario, type Source } from '../types';

/**
 * Case 6. The case file is a set of SYNTHETIC documents (public/foundry/supplier-contracts) indexed in Foundry IQ.
 * Logística Meridiana, Contoso Telecom, Fabrikam Networks and Northwind Communications are fictional,
 * and so are the web sources below (.example domains).
 */
const DOCS = '/foundry/supplier-contracts';
const DOC_PUBLISHER = 'Logística Meridiana · Procurement (synthetic)';

/** Same text as REFERENCE_PROMPT in foundry/run-agent.mjs (checked by integrity.test.ts). */
const question = l(
  'Revisa las tres ofertas del expediente PROC-TEL-2026-031 (Contoso Telecom, Fabrikam Networks y Northwind Communications) y completa nuestra comparativa actual con una revisión reputacional actualizada de cada proveedor: subidas de precio y cláusulas de IPC, reclamaciones y satisfacción de clientes, caídas de servicio, sanciones y reseñas de usuarios. Dame la matriz de decisión ponderada sobre 100, con fuentes, y tu recomendación para el comité del 10 de diciembre.',
  'Review the three offers in file PROC-TEL-2026-031 (Contoso Telecom, Fabrikam Networks and Northwind Communications) and complete our current comparison with an up-to-date reputation review of each provider: price increases and CPI clauses, complaints and customer satisfaction, service outages, regulatory fines and user reviews. Give me the weighted decision matrix out of 100, with sources, and your recommendation for the December 10 committee.',
);

const doc = (id: string, file: string, title: string, date: string, excerpt: string, es: string): Source => ({
  id,
  kind: 'doc',
  title,
  url: `${DOCS}/${file}`,
  publisher: DOC_PUBLISHER,
  language: 'en',
  date,
  excerpt,
  tr: { es },
});

const DOC_IDS = ['sc-doc-ctx', 'sc-doc-ct', 'sc-doc-fb', 'sc-doc-nw', 'sc-doc-cmp', 'sc-doc-inc'];
const AUTO = { mode: 'lite' } as const;

export const contracts: Scenario = {
  id: 'supplier-contracts',
  num: 6,
  icon: 'Handshake',
  primaryClient: 'energy',
  sector: l('Compras · Proveedores TIC', 'Procurement · ICT suppliers'),
  title: l('Contratos de proveedores con Foundry IQ y Web IQ', 'Supplier contracts with Foundry IQ and Web IQ'),
  tagline: l(
    'Un agente de Foundry lee tres ofertas de telecomunicaciones con Foundry IQ y completa la decisión con la reputación actual de cada proveedor, con fecha y fuente.',
    'A Foundry agent reads three telecom offers with Foundry IQ and completes the decision with each provider’s current reputation, with date and source.',
  ),
  summary: l(
    'Logística Meridiana renueva sus telecomunicaciones y tiene tres ofertas. Un agente de Foundry lee ofertas, comparativa e incidencias con Foundry IQ y lanza seis búsquedas auto de Web IQ en paralelo: subidas de precio, reclamaciones, caídas y reseñas. La reputación cambia el orden de la comparativa. Empresas, ofertas y fuentes son ficticias.',
    'Logística Meridiana is renewing its telecom services and has three offers. A Foundry agent reads the offers, comparison and incident log with Foundry IQ and runs six parallel Web IQ auto searches: price increases, complaints, outages and reviews. Reputation changes the order of the comparison. Companies, offers and sources are fictitious.',
  ),
  need: l(
    'Elegir proveedor con lo que dice su contrato y con lo que se dice de él hoy.',
    'Choose a supplier based on what its contract says and on what is being said about it today.',
  ),
  clientFit: {
    energy: l(
      'Homologación y renovación de proveedores críticos: contratos internos más reputación, sanciones y noticias recientes.',
      'Qualifying and renewing critical suppliers: internal contracts plus reputation, sanctions and recent news.',
    ),
    hospitality: l(
      'Conectividad de cada hotel: elegir operador por precio, SLA y lo que dicen hoy sus clientes.',
      'Connectivity for every hotel: choosing an operator on price, SLA and what its customers say today.',
    ),
    travel: l(
      'Contratos de comunicaciones del contact center y de las oficinas en varios países.',
      'Communications contracts for the contact centre and offices across several countries.',
    ),
    insurance: l(
      'Telefonía del contact center de siniestros y de la red de oficinas: precio estable y SLA exigible.',
      'Telephony for the claims contact centre and the branch network: stable prices and an enforceable SLA.',
    ),
    'public-sector': l(
      'Renovación de servicios de telecomunicaciones: contrastar las ofertas con datos públicos, fechados y verificables.',
      'Renewing telecom services: checking offers against public, dated and verifiable data.',
    ),
  },
  endpoints: ['auto'],
  foundry: {
    name: 'supplier-contract-reviewer',
    project: '<your-foundry-project>',
    knowledgeBase: 'kb-supplier-contracts',
    tools: ['foundry_iq_contracts', 'web_iq'],
    prompt: question,
    docs: DOC_IDS,
    portal: 'https://ai.azure.com/',
  },
  sources: [
    doc(
      'sc-doc-ctx',
      '00-context-and-requirements.md',
      'Logística Meridiana · Telecommunications services renewal 2027-2029',
      '2026-10-15T00:00:00+02:00',
      'The committee has no objective, current data for the reputation criterion. It must be completed before the decision with recent external sources…',
      'El comité no tiene datos objetivos y actuales para el criterio de reputación. Hay que completarlo antes de decidir con fuentes externas recientes…',
    ),
    doc(
      'sc-doc-ct',
      '01-offer-contoso-telecom.md',
      'Services offer · Contoso Telecom for Logística Meridiana',
      '2026-10-09T00:00:00+02:00',
      'Clause 7.2. Fees are updated every January 1 by the year-on-year change in the general CPI plus 1 percentage point. The update has no cap…',
      'Cláusula 7.2. Las cuotas se actualizan cada 1 de enero con el IPC general interanual más 1 punto. La actualización no tiene tope…',
    ),
    doc(
      'sc-doc-fb',
      '02-offer-fabrikam-networks.md',
      'Services offer · Fabrikam Networks for Logística Meridiana',
      '2026-10-13T00:00:00+02:00',
      'Clause 9.4. Fabrikam may change prices or terms for commercial or market reasons with one month of notice…',
      'Cláusula 9.4. Fabrikam puede cambiar precios o condiciones por motivos comerciales o de mercado con un mes de preaviso…',
    ),
    doc(
      'sc-doc-nw',
      '03-renewal-northwind-communications.md',
      'Renewal offer · Northwind Communications for Logística Meridiana',
      '2026-10-14T00:00:00+02:00',
      'The 8-hour MTTR at the warehouses does not meet the 6-hour requirement. Northwind can offer an optional Premium Repair service for €35 per month and site.',
      'El MTTR de 8 horas en almacenes no cumple el requisito de 6 horas. Northwind puede ofrecer Reparación Premium opcional por 35 € al mes y sede.',
    ),
    doc(
      'sc-doc-cmp',
      '04-current-comparison.md',
      'Current comparison of offers · File PROC-TEL-2026-031',
      '2026-10-20T00:00:00+02:00',
      'Subtotal out of 80: Contoso 57.5, Fabrikam 66.0, Northwind 60.8. A difference of 6 points or more on reputation would change the order.',
      'Subtotal sobre 80: Contoso 57,5, Fabrikam 66,0, Northwind 60,8. Una diferencia de 6 puntos o más en reputación cambiaría el orden.',
    ),
    doc(
      'sc-doc-inc',
      '05-incident-log-2026.md',
      'Telecommunications incident log 2026 · Logística Meridiana',
      '2026-10-01T00:00:00+02:00',
      'Jul 22, 2026, Getafe warehouse: 9 h 15 min outage, outside the SLA. Estimated impact about €160,000 against an SLA credit of €16.25.',
      '22-jul-2026, almacén de Getafe: caída de 9 h 15 min, fuera del SLA. Impacto estimado de unos 160.000 € frente a un crédito de 16,25 €.',
    ),
    {
      id: 'sc-fb-price',
      kind: 'news',
      title: 'Fabrikam Networks raises business fees 6.5% mid-contract',
      url: 'https://telecombusinessdaily.example/2026/10/fabrikam-mid-contract-increase',
      publisher: 'Telecom Business Daily (fictitious)',
      language: 'en',
      date: '2026-10-06T08:40:00Z',
      excerpt: 'Fabrikam Networks told business customers that fees rise 6.5% on November 1 under the clause that lets it change prices with one month of notice.',
      tr: { es: 'Fabrikam Networks comunicó a sus clientes empresa una subida del 6,5 % el 1 de noviembre con la cláusula que le permite cambiar precios con un mes de preaviso.' },
    },
    {
      id: 'sc-ct-price',
      kind: 'news',
      title: 'Contoso Telecom confirms CPI plus one point for business fees in January 2027',
      url: 'https://telecombusinessdaily.example/2026/10/contoso-cpi-2027',
      publisher: 'Telecom Business Daily (fictitious)',
      language: 'en',
      date: '2026-10-22T10:15:00Z',
      excerpt: 'Contoso Telecom will again update business fees on January 1 by the October CPI plus one point. In January 2026 the increase reached 3.8%.',
      tr: { es: 'Contoso Telecom volverá a actualizar las cuotas de empresa el 1 de enero con el IPC de octubre más un punto. En enero de 2026 la subida fue del 3,8 %.' },
    },
    {
      id: 'sc-ct-outage',
      kind: 'news',
      title: 'Una caída del SD-WAN de Contoso Telecom deja sin red a 300 empresas durante cinco horas',
      url: 'https://redesyempresa.example/2026/09/caida-sdwan-contoso',
      publisher: 'Redes y Empresa (ficticio)',
      language: 'es',
      date: '2026-09-18T16:05:00+02:00',
      excerpt: 'Un fallo en la plataforma SD-WAN de Contoso Telecom dejó sin conexión durante cinco horas a unas 300 empresas. La operadora aplicó créditos de servicio.',
      tr: { en: 'A failure in the Contoso Telecom SD-WAN platform left about 300 businesses offline for five hours. The operator applied service credits.' },
    },
    {
      id: 'sc-complaints',
      kind: 'web',
      title: 'Informe de reclamaciones de telecomunicaciones · primer semestre de 2026',
      url: 'https://usuariostelecom.example/informes/reclamaciones-2026-s1',
      publisher: 'Oficina de Usuarios de Telecomunicaciones (ficticia)',
      language: 'es',
      date: '2026-10-09T09:00:00+02:00',
      excerpt: 'Reclamaciones por cada 10.000 líneas de empresa: Fabrikam Networks 4,8; Contoso Telecom 2,9; Northwind Communications 1,7. Lidera la facturación.',
      tr: { en: 'Complaints per 10,000 business lines: Fabrikam Networks 4.8; Contoso Telecom 2.9; Northwind Communications 1.7. Billing is the top reason.' },
    },
    {
      id: 'sc-fb-reviews',
      kind: 'web',
      title: 'Fabrikam Networks business reviews',
      url: 'https://probizreviews.example/telecom/fabrikam-networks',
      publisher: 'ProBiz Reviews (fictitious)',
      language: 'en',
      date: '2026-10-25T00:00:00Z',
      excerpt: '2.6 out of 5 from 1,240 business reviews. Most frequent complaints in 2026: unannounced price changes and slow repairs outside business hours.',
      tr: { es: '2,6 sobre 5 con 1.240 reseñas de empresas. Quejas más frecuentes en 2026: cambios de precio sin aviso y reparaciones lentas fuera del horario laboral.' },
    },
    {
      id: 'sc-nw-reviews',
      kind: 'web',
      title: 'Northwind Communications business reviews',
      url: 'https://probizreviews.example/telecom/northwind-communications',
      publisher: 'ProBiz Reviews (fictitious)',
      language: 'en',
      date: '2026-10-25T00:00:00Z',
      excerpt: '4.1 out of 5 from 860 business reviews. Customers praise the account managers; the main complaint is repair time at industrial sites.',
      tr: { es: '4,1 sobre 5 con 860 reseñas de empresas. Los clientes valoran a sus gestores; la queja principal es el tiempo de reparación en naves industriales.' },
    },
    {
      id: 'sc-nw-news',
      kind: 'news',
      title: 'Northwind Communications extiende la Reparación Premium 24×7 a sus clientes logísticos',
      url: 'https://logisticahoy.example/2026/10/northwind-reparacion-premium',
      publisher: 'Logística Hoy (ficticio)',
      language: 'es',
      date: '2026-10-14T11:30:00+02:00',
      excerpt: 'Northwind Communications ofrece a sus clientes logísticos Reparación Premium 24×7, con 6 horas de tiempo de reparación en naves y almacenes.',
      tr: { en: 'Northwind Communications offers its logistics customers 24×7 Premium Repair, with a 6-hour repair time at industrial sites and warehouses.' },
    },
  ],
  variants: {
    webiq: {
      label: l('Con Web IQ', 'With Web IQ'),
      desc: l(
        'Foundry IQ lee el expediente interno; Web IQ auto añade evidencia pública con fecha en una sola ronda paralela.',
        'Foundry IQ reads the internal case file; Web IQ auto adds dated public evidence in one parallel round.',
      ),
      citations: ['sc-doc-cmp', 'sc-doc-fb', 'sc-fb-price', 'sc-complaints', 'sc-fb-reviews', 'sc-ct-price', 'sc-ct-outage', 'sc-nw-reviews', 'sc-nw-news', 'sc-doc-nw', 'sc-doc-inc'],
      steps: [
        { kind: 'user', id: 'u', text: question },
        {
          kind: 'plan',
          id: 'p',
          text: l(
            'Plan: leer el expediente con Foundry IQ (comparativa, ofertas e incidencias), lanzar seis búsquedas auto de Web IQ en paralelo sobre precios, reclamaciones, caídas y reseñas, y puntuar solo el criterio que falta: reputación.',
            'Plan: read the case file with Foundry IQ (comparison, offers and incidents), run six parallel Web IQ auto searches on prices, complaints, outages and reviews, and score only the missing criterion: reputation.',
          ),
        },
        {
          kind: 'kb',
          id: 'k',
          label: l('Expediente PROC-TEL-2026-031', 'File PROC-TEL-2026-031'),
          knowledgeBase: 'kb-supplier-contracts',
          queries: [
            'current comparison: provisional scores, missing criterion and deadlines',
            'price review clauses (CPI) and early termination penalties',
            'SLA, MTTR and service credits for each provider',
            '2026 incidents and business impact of outages',
          ],
          results: ['sc-doc-cmp', 'sc-doc-fb', 'sc-doc-ct', 'sc-doc-nw', 'sc-doc-inc', 'sc-doc-ctx'],
          latencyMs: 860,
        },
        {
          kind: 'reason',
          id: 'r1',
          text: l(
            'La comparativa provisional sobre 80 da Fabrikam 66,0, Northwind 60,8 y Contoso 57,5. Falta la reputación (20 puntos) y una diferencia de 6 puntos cambiaría el orden. Riesgos que comprobar fuera: la cláusula 9.4 de Fabrikam y el MTTR de 8 h de Northwind en almacenes.',
            'The provisional comparison out of 80 gives Fabrikam 66.0, Northwind 60.8 and Contoso 57.5. Reputation (20 points) is missing and a 6-point gap would change the order. Risks to check outside: Fabrikam clause 9.4 and Northwind’s 8-hour MTTR at warehouses.',
          ),
        },
        {
          kind: 'calls',
          id: 'c1',
          calls: [
            {
              id: 'w1',
              endpoint: 'auto',
              label: l('Fabrikam · cambios de precio', 'Fabrikam · price changes'),
              request: { query: 'Fabrikam Networks price increase business customers 2026', language: 'en', ...AUTO, responseFilter: ['news'] },
              latencyMs: 412,
              results: ['sc-fb-price'],
            },
            {
              id: 'w2',
              endpoint: 'auto',
              label: l('Contoso · actualización 2027', 'Contoso · 2027 update'),
              request: { query: 'Contoso Telecom business fees CPI January 2027', language: 'en', ...AUTO, responseFilter: ['news'] },
              latencyMs: 388,
              results: ['sc-ct-price'],
            },
            {
              id: 'w3',
              endpoint: 'auto',
              label: l('Caídas de servicio · es-ES', 'Service outages · es-ES'),
              request: { query: 'caída servicio empresas Contoso Telecom Fabrikam Networks Northwind 2026', language: 'es', region: 'ES', ...AUTO, responseFilter: ['news'] },
              latencyMs: 436,
              results: ['sc-ct-outage'],
            },
            {
              id: 'w4',
              endpoint: 'auto',
              label: l('Reclamaciones oficiales · es-ES', 'Official complaints · es-ES'),
              request: { query: 'reclamaciones telecomunicaciones líneas de empresa primer semestre 2026', language: 'es', region: 'ES', ...AUTO, responseFilter: ['web'] },
              latencyMs: 401,
              results: ['sc-complaints'],
            },
            {
              id: 'w5',
              endpoint: 'auto',
              label: l('Reseñas de usuarios', 'User reviews'),
              request: { query: 'Fabrikam Networks Northwind Communications Contoso Telecom business reviews', language: 'en', ...AUTO, responseFilter: ['web'] },
              latencyMs: 377,
              results: ['sc-fb-reviews', 'sc-nw-reviews'],
            },
            {
              id: 'w6',
              endpoint: 'auto',
              label: l('Northwind · reparación en almacenes', 'Northwind · warehouse repairs'),
              request: { query: 'Northwind Communications reparación 24x7 almacenes', language: 'es', region: 'ES', ...AUTO, responseFilter: ['news'] },
              latencyMs: 395,
              results: ['sc-nw-news'],
            },
          ],
        },
        {
          kind: 'reason',
          id: 'r2',
          text: l(
            'Fabrikam ya usó este año un cambio unilateral de precio y lidera las reclamaciones; Northwind tiene las mejores reseñas y su Reparación Premium resuelve el MTTR. Reputación: Contoso 13, Fabrikam 8, Northwind 15. La diferencia de 7 puntos invierte los dos primeros puestos.',
            'Fabrikam already used a unilateral price change this year and leads complaints; Northwind has the best reviews and its Premium Repair fixes the MTTR gap. Reputation: Contoso 13, Fabrikam 8, Northwind 15. The 7-point gap reverses the top two.',
          ),
        },
        {
          kind: 'answer',
          id: 'a',
          text: l(
            '**La reputación cambia el orden.** Sin ella, Fabrikam Networks lideraba por 5,2 puntos gracias al precio [1]. Su cláusula 9.4 permite cambiar precios con un mes de preaviso [2] y en octubre ya la usó para subir un 6,5 % a sus clientes empresa [3]. Además, tiene más reclamaciones por cada 10.000 líneas (4,8) [4] y una valoración de 2,6 sobre 5 [5]: reputación 8/20.\n\nContoso Telecom vuelve a aplicar IPC + 1 en enero de 2027 [6] y tuvo una caída de SD-WAN de cinco horas en septiembre [7]: 13/20. Northwind Communications tiene menos reclamaciones (1,7) [4], 4,1 sobre 5 en reseñas [8] y ya ofrece Reparación Premium 24×7 con 6 horas en almacenes [9], que cubre el requisito que incumple su oferta [10] y habría acortado la caída de Getafe [11]: 15/20.\n\n**Recomendación para el comité del 10 de diciembre:** adjudicar a Northwind (75,8) con la Reparación Premium incluida y usar la oferta de Fabrikam (74,0) para negociar. Si se elige Fabrikam, limitar la cláusula 9.1 al 3 % y eliminar la 9.4.',
            '**Reputation changes the order.** Without it, Fabrikam Networks led by 5.2 points thanks to price [1]. Its clause 9.4 allows price changes with one month of notice [2], and in October it already used it to raise business fees by 6.5% [3]. It also has the most complaints per 10,000 lines (4.8) [4] and a 2.6 out of 5 rating [5]: reputation 8/20.\n\nContoso Telecom applies CPI + 1 again in January 2027 [6] and had a five-hour SD-WAN outage in September [7]: 13/20. Northwind Communications has the fewest complaints (1.7) [4], a 4.1 out of 5 rating [8] and now offers 24×7 Premium Repair with 6 hours at warehouses [9], which covers the requirement its offer misses [10] and would have shortened the Getafe outage [11]: 15/20.\n\n**Recommendation for the December 10 committee:** award to Northwind (75.8) with Premium Repair included and use the Fabrikam offer (74.0) as leverage. If Fabrikam is chosen, cap clause 9.1 at 3% and remove 9.4.',
          ),
          flags: [l('Foundry IQ + Web IQ', 'Foundry IQ + Web IQ'), l('Fuentes con fecha', 'Dated sources'), l('Agente ejecutable en vivo', 'Agent runnable live')],
          artifact: {
            kind: 'table',
            title: l('Matriz de decisión con reputación · PROC-TEL-2026-031', 'Decision matrix with reputation · PROC-TEL-2026-031'),
            columns: [l('Criterio (peso)', 'Criterion (weight)'), l('Contoso Telecom', 'Contoso Telecom'), l('Fabrikam Networks', 'Fabrikam Networks'), l('Northwind Communications', 'Northwind Communications')],
            rows: [
              [
                { text: l('Precio (40)', 'Price (40)') },
                { text: l('29,5 · TCO 193.810 €', '29.5 · TCO €193,810'), cite: 1 },
                { text: l('40,0 · TCO 184.151 €', '40.0 · TCO €184,151'), cite: 1, tone: 'ok' },
                { text: l('33,8 · TCO 189.852 €', '33.8 · TCO €189,852'), cite: 1 },
              ],
              [
                { text: l('SLA (25)', 'SLA (25)') },
                { text: l('23,0 · MTTR 4 h, 24×7', '23.0 · MTTR 4 h, 24×7'), tone: 'ok' },
                { text: l('17,0 · MTTR 6 h en horario laboral', '17.0 · MTTR 6 h in business hours'), tone: 'warn' },
                { text: l('14,0 · MTTR 8 h en almacenes', '14.0 · MTTR 8 h at warehouses'), cite: 10, tone: 'bad' },
              ],
              [
                { text: l('Flexibilidad (15)', 'Flexibility (15)') },
                { text: l('5,0 · 36 meses; salida: 100 % de lo pendiente', '5.0 · 36 months; exit: 100% of what remains'), tone: 'warn' },
                { text: l('9,0 · 24 meses; salida: 50 %', '9.0 · 24 months; exit: 50%') },
                { text: l('13,0 · 24 meses; penalización proporcional', '13.0 · 24 months; pro-rata penalty'), tone: 'ok' },
              ],
              [
                { text: l('Reputación (20)', 'Reputation (20)') },
                { text: l('13 · caída de SD-WAN de 5 h', '13 · 5-hour SD-WAN outage'), cite: 7 },
                { text: l('8 · subida a mitad de contrato', '8 · mid-contract price increase'), cite: 3, tone: 'bad' },
                { text: l('15 · menos reclamaciones', '15 · fewest complaints'), cite: 4, tone: 'ok' },
              ],
              [
                { text: l('Total (100)', 'Total (100)') },
                { text: l('70,5', '70.5') },
                { text: l('74,0', '74.0') },
                { text: l('75,8', '75.8'), tone: 'ok' },
              ],
              [
                { text: l('Qué negociar', 'What to negotiate') },
                { text: l('Tope a la cláusula IPC + 1', 'Cap on the CPI + 1 clause'), cite: 6 },
                { text: l('Tope del 3 % en la 9.1 y quitar la 9.4', '3% cap in 9.1 and remove 9.4'), cite: 2, tone: 'warn' },
                { text: l('Incluir Reparación Premium (MTTR 6 h)', 'Include Premium Repair (MTTR 6 h)'), cite: 9 },
              ],
            ],
            note: l(
              'Precio, SLA y flexibilidad vienen de la comparativa interna; Web IQ solo completa la reputación. La oferta de Fabrikam caduca el 27 de noviembre, antes del comité.',
              'Price, SLA and flexibility come from the internal comparison; Web IQ only fills in reputation. The Fabrikam offer expires on November 27, before the committee.',
            ),
          },
        },
      ],
    },
  },
  live: [
    {
      label: l('Reputación de un proveedor (es-ES)', 'Supplier reputation (es-ES)'),
      endpoint: 'auto',
      body: { query: '{client} proveedor subida de precios reclamaciones', language: 'es', region: 'ES', mode: 'lite', responseFilter: ['news', 'web'] },
    },
    {
      label: l('Subidas de tarifas de telecomunicaciones para empresas', 'Business telecom price increases'),
      endpoint: 'auto',
      body: { query: 'business telecom price increase CPI clause 2027', language: 'en', mode: 'lite', responseFilter: ['news'] },
    },
    {
      label: l('Caídas de servicio de operadores', 'Operator service outages'),
      endpoint: 'auto',
      body: { query: 'caída servicio operador empresas fibra', language: 'es', region: 'ES', mode: 'lite', responseFilter: ['news'] },
    },
  ],
  takeaways: [
    l('Foundry IQ lee los contratos; Web IQ añade lo que no está en ellos: subidas, caídas y reclamaciones con fecha.', 'Foundry IQ reads the contracts; Web IQ adds what is not in them: price increases, outages and complaints, with dates.'),
    l('Seis búsquedas auto en paralelo y en dos idiomas caben en un solo turno del agente, con fecha y fuente en cada resultado.', 'Six parallel auto searches in two languages fit in a single agent turn, with a date and source on every result.'),
    l('La reputación cambia el orden y también lo que hay que negociar: el mismo agente se ejecuta en vivo en la pestaña de Foundry.', 'Reputation changes the order and what to negotiate: the same agent runs live in the Foundry tab.'),
  ],
};
