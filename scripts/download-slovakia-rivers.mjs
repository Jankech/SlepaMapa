import fs from 'node:fs/promises';

const config = JSON.parse(await fs.readFile('exercises/Slovensko/rieky.json', 'utf8'));
const items = config.items;
const endpoint = 'https://trial.discomap.eea.europa.eu/arcgis/rest/services/FSD_SurfaceWaterBodyCentreline2022/MapServer/0/query';
const params = new URLSearchParams({
  where: "countryCode='SK'",
  outFields: 'OBJECTID,geographicalNameText,countryCode',
  returnGeometry: 'true',
  outSR: '4326',
  f: 'geojson',
  resultRecordCount: '2000'
});
const response = await fetch(endpoint, {
  method: 'POST',
  headers: { 'content-type': 'application/x-www-form-urlencoded;charset=UTF-8' },
  body: params,
  signal: AbortSignal.timeout(120000)
});
if (!response.ok) throw new Error(`EEA ArcGIS HTTP ${response.status}`);
const result = await response.json();
if (result.error) throw new Error(`EEA ArcGIS query failed: ${JSON.stringify(result.error)}`);
const sourceFeatures = result.features || [];
if (!sourceFeatures.length) throw new Error('EEA returned no Slovak river geometries.');
const normalize = value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const aliases = new Map(items.map(item => [normalize(item.name), item.name]));
for (const [alias, canonical] of [
  ['Tisza','Tisa'], ['Ipoly','Ipeľ'], ['Hernad','Hornád'], ['Hernád','Hornád'],
  ['Sajo','Slaná'], ['Sajó','Slaná'], ['Ipeľ','Ipeľ'], ['Dunaj','Dunaj']
]) aliases.set(normalize(alias), canonical);
const grouped = new Map();
for (const feature of sourceFeatures) {
  const name = feature.properties?.geographicalNameText;
  const canonical = aliases.get(normalize(name));
  if (!canonical || !feature.geometry) continue;
  const geometry = feature.geometry;
  const lines = geometry.type === 'LineString' ? [geometry.coordinates]
    : geometry.type === 'MultiLineString' ? geometry.coordinates : [];
  if (!lines.length) continue;
  if (!grouped.has(canonical)) grouped.set(canonical, []);
  grouped.get(canonical).push(...lines);
}
const missing = items.map(item => item.name).filter(name => !grouped.has(name));
if (missing.length) {
  const candidates = [...new Set(sourceFeatures.map(f => f.properties?.geographicalNameText).filter(Boolean))].slice(0,100);
  throw new Error(`EEA data matched ${items.length-missing.length}/${items.length} rivers. Missing: ${missing.join(', ')}. Available names: ${candidates.join('; ')}`);
}
const features = items.map(item => {
  const lines = grouped.get(item.name);
  return {
    type: 'Feature',
    properties: { name: item.name, objectid: item.number, source: 'European Environment Agency – WFD Surface Water Body Centreline 2022' },
    geometry: lines.length === 1
      ? { type: 'LineString', coordinates: lines[0] }
      : { type: 'MultiLineString', coordinates: lines }
  };
});
const collection = {
  type: 'FeatureCollection',
  name: 'Slovakia rivers',
  attribution: '© European Environment Agency – WFD Surface Water Body Centreline 2022',
  features
};
await fs.mkdir('geodata', { recursive: true });
await fs.writeFile('geodata/slovakia-rivers.geojson', JSON.stringify(collection));
console.log(`Saved local geometry for all ${features.length} rivers from ${sourceFeatures.length} EEA waterbody centreline features.`);
