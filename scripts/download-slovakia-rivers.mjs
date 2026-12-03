import fs from 'node:fs/promises';

const config = JSON.parse(await fs.readFile('exercises/Slovensko/rieky.json', 'utf8'));
const source = 'https://ags.geology.sk/arcgis/rest/services/Podklady/Podklad3/MapServer/35/query';
const pageSize = 1000;
const all = [];
for (let offset = 0; ; offset += pageSize) {
  const url = new URL(source);
  for (const [key, value] of Object.entries({
    where: '1=1',
    outFields: 'objectid,nazov',
    returnGeometry: 'true',
    outSR: '4326',
    f: 'geojson',
    resultRecordCount: String(pageSize),
    resultOffset: String(offset)
  })) url.searchParams.set(key, value);
  const response = await fetch(url);
  if (!response.ok) throw new Error(`ArcGIS HTTP ${response.status}`);
  const page = await response.json();
  if (page.error) throw new Error(page.error.message || 'ArcGIS query failed');
  const features = page.features || [];
  all.push(...features);
  if (features.length < pageSize && !page.exceededTransferLimit) break;
  if (offset > 100000) throw new Error('Unexpectedly large ArcGIS result');
}
const normalize = value => String(value || '').normalize('NFD').replace(/\\p{Diacritic}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const items = config.items;
const output = [];
const matched = new Set();
for (const feature of all) {
  if (!feature.geometry) continue;
  const sourceName = feature.properties?.nazov;
  const item = items.find(entry => [entry.name, ...(entry.aliases || [])].some(alias => normalize(alias) === normalize(sourceName)));
  if (!item) continue;
  matched.add(item.name);
  output.push({
    type: 'Feature',
    properties: { name: item.name, objectid: feature.properties?.objectid, source: 'ŠGÚDŠ – Podklady/Podklad3, vrstva Rieky (35)' },
    geometry: feature.geometry
  });
}
if (matched.size < 10) throw new Error(`Only ${matched.size}/${items.length} exercise rivers matched. Source fields: ${[...new Set(all.map(f => f.properties?.nazov).filter(Boolean))].slice(0, 40).join(', ')}`);
const collection = {
  type: 'FeatureCollection',
  name: 'Slovakia rivers – ŠGÚDŠ',
  attribution: 'Zdroj geometrie: ŠGÚDŠ, služba Podklady/Podklad3, vrstva Rieky (35).',
  features: output
};
await fs.mkdir('geodata', { recursive: true });
await fs.writeFile('geodata/slovakia-rivers.geojson', JSON.stringify(collection));
console.log(`Saved ${output.length} river geometries for ${matched.size}/${items.length} named rivers.`);
console.log('Matched:', [...matched].join(', '));
