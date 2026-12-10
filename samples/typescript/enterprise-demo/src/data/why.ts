// Copyright (c) Microsoft Corporation.
// Licensed under the MIT License.

import { l, type L, type Mark } from './types';

export const APPROACHES: L[] = [l('Scrapers y APIs propias', 'In-house scrapers and APIs'), l('Microsoft Web IQ', 'Microsoft Web IQ')];

export const CAPABILITIES: { row: L; marks: [Mark, Mark] }[] = [
  { row: l('URL, fecha y pasaje verificables en la respuesta', 'Verifiable URL, date and passage in the response'), marks: ['partial', 'yes'] },
  { row: l('Mercado, idioma y ubicación por consulta', 'Market, language and location per query'), marks: ['yes', 'yes'] },
  { row: l('Restringir o excluir dominios', 'Restrict or exclude domains'), marks: ['yes', 'yes'] },
  { row: l('Leer una URL pública concreta en vivo', 'Read a specific public URL live'), marks: ['partial', 'yes'] },
  { row: l('Noticias, imágenes y vídeos desde una API', 'News, images and videos through one API'), marks: ['partial', 'yes'] },
  { row: l('Tiempo y hora local estructurados', 'Structured weather and local time'), marks: ['partial', 'yes'] },
  { row: l('Integración REST, SDK o MCP con cualquier modelo', 'REST, SDK or MCP integration with any model'), marks: ['yes', 'yes'] },
  { row: l('Rastro por llamada para auditoría', 'Per-call trace for auditing'), marks: ['partial', 'yes'] },
  { row: l('Sin proxies, navegadores ni infraestructura de crawling', 'No proxies, browsers or crawling infrastructure'), marks: ['no', 'yes'] },
];

export const CAPABILITIES_NOTE = l(
  'La cobertura de una solución propia depende de lo que se construya y mantenga. Web IQ proporciona los endpoints y las evidencias; la aplicación sigue siendo responsable de la orquestación y del uso seguro de los resultados.',
  'Coverage in a custom solution depends on what you build and maintain. Web IQ provides the endpoints and evidence; the application remains responsible for orchestration and safe use of results.',
);

export const POSITIONING = l(
  'Web IQ está pensado para aplicaciones que necesitan integrar evidencia web reciente y estructurada, no solo mostrar una respuesta generada. Combina búsqueda vertical, lectura de páginas públicas y datos estructurados mediante REST, SDK o MCP.',
  'Web IQ is designed for applications that need to integrate recent, structured web evidence—not just display a generated answer. It combines vertical search, public-page reading and structured data through REST, SDK or MCP.',
);

export const NOTES: { title: L; text: L; link?: L; url?: string }[] = [
  {
    title: l('Cómo mostrar los resultados', 'How to display results'),
    text: l(
      'Muestra como máximo 200 caracteres por fuente (o menos si el editor lo limita), con atribución y enlace junto a la respuesta.',
      'Show at most 200 characters per source (or less if the publisher limits it), with attribution and a link beside the answer.',
    ),
  },
  {
    title: l('Qué se puede guardar', 'What you can store'),
    text: l('Consulta la documentación oficial:', 'Read the official documentation:'),
    link: l('Términos de uso', 'Terms of Use'),
    url: 'https://www.microsoft.com/en-us/webiq/webiq-legal',
  },
  {
    title: l('Datos y cumplimiento', 'Data and compliance'),
    text: l('Consulta las preguntas frecuentes oficiales:', 'Read the official FAQ:'),
    link: l('Preguntas frecuentes', 'Frequently asked questions'),
    url: 'https://learn.microsoft.com/en-us/web-iq/resources/faq',
  },
  {
    title: l('Editores y uso del contenido', 'Publishers and content use'),
    text: l(
      'Las tarifas que pueda cobrar un editor de noticias corren por cuenta del cliente. Comprueba en los términos las restricciones de uso del contenido.',
      'Any fees a news publisher may charge are the customer’s responsibility. Check the terms for content-use restrictions.',
    ),
  },
  {
    title: l('Requisitos y límites', 'Requirements and limits'),
    text: l(
      'Necesita una suscripción de Azure de pago. El límite por defecto es de 15 consultas por segundo por AppID; browse solo admite URLs públicas.',
      'A paid Azure subscription is required. The default limit is 15 queries per second per AppID; browse only accepts public URLs.',
    ),
  },
  {
    title: l('auto es de disponibilidad general', 'auto is generally available'),
    text: l(
      'auto está disponible con carácter general desde el 17 de noviembre de 2026. La API puede evolucionar; comprueba la documentación y los precios vigentes.',
      'auto has been generally available since 17 November 2026. The API may evolve; check the current documentation and pricing.',
    ),
  },
  {
    title: l('Imágenes, vídeos y seguridad', 'Images, videos and safety'),
    text: l(
      'De imágenes y vídeos solo se usan los metadatos y se muestran mediante las URLs devueltas. La protección frente a prompt injection es responsabilidad del orquestador.',
      'For images and videos, only metadata is used and displayed through the returned URLs. Protection against prompt injection is the orchestrator’s responsibility.',
    ),
  },
];

export const DOCS: { label: L; url: string }[] = [
  { label: l('Documentación de Web IQ', 'Web IQ documentation'), url: 'https://learn.microsoft.com/en-us/web-iq/' },
  { label: l('Benchmarks oficiales', 'Official benchmarks'), url: 'https://learn.microsoft.com/en-us/web-iq/concepts/benchmarks' },
  { label: l('Preguntas frecuentes', 'Frequently asked questions'), url: 'https://learn.microsoft.com/en-us/web-iq/resources/faq' },
  { label: l('Precios de Web IQ', 'Web IQ pricing'), url: 'https://learn.microsoft.com/en-us/web-iq/resources/pricing' },
  { label: l('Página del producto', 'Product page'), url: 'https://www.microsoft.com/en-us/webiq' },
  { label: l('Términos de uso de Web IQ', 'Web IQ terms of use'), url: 'https://www.microsoft.com/en-us/webiq/webiq-legal' },
  { label: l('Portal: claves y playground', 'Portal: keys and playground'), url: 'https://webiq.microsoft.ai/playground' },
];
