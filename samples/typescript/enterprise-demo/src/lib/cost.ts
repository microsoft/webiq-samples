// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import type { Endpoint, Lang } from '../data/types';

/** Public list prices in USD per 1,000 calls (checked 16 Nov 2026). */
export const WEBIQ_PRICE_PER_1K: Record<Endpoint, number> = { web: 7, news: 7, images: 7, videos: 7, browse: 1, auto: 8 };
export const PRICES_CHECKED = '2026-11-16';

export const callPrice = (e: Endpoint): number => WEBIQ_PRICE_PER_1K[e] / 1000;

const locale = (lang: Lang) => (lang === 'es' ? 'es-ES' : 'en-US');

export function fmtUSD(x: number, lang: Lang): string {
  const digits = x === 0 ? 0 : x < 0.01 ? 4 : x < 1 ? 3 : x < 100 ? 2 : 0;
  return new Intl.NumberFormat(locale(lang), {
    style: 'currency',
    currency: 'USD',
    currencyDisplay: 'narrowSymbol',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(x);
}

export const fmtInt = (n: number, lang: Lang): string => new Intl.NumberFormat(locale(lang)).format(Math.round(n));

export function fmtMs(ms: number, lang: Lang): string {
  if (Math.round(ms) < 1000) return `${Math.round(ms)} ms`;
  return `${new Intl.NumberFormat(locale(lang), { maximumFractionDigits: 1 }).format(ms / 1000)} s`;
}

/** «2s» → 2000 */
export function parseRetryAfter(v: string | undefined): number {
  const m = /^(\d+(?:\.\d+)?)\s*s$/.exec(v ?? '');
  return m ? Number(m[1]) * 1000 : 0;
}
