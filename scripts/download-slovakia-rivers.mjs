import fs from 'node:fs/promises';

const config = JSON.parse(await fs.readFile('exercises/Slovensko/rieky.json', 'utf8'));
const items = config.items;
const bbox = '(47.7,16.8,49.7,22.6)';
const query = `[out:json][timeout:180];way["waterway"="river"]${bbox};out tags geom;`;
const endpoints = [
  'https://overpass-api.de/api/interpreter',
  'https://overpass.kumi.systems/api/interpreter',
  'https://overpass.private.coffee/api/interpreter'
];
let data, lastError;
for (const endpoint of endpoints) {
  try {
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: { 'content-type': 'application/x-www-form-urlencoded;charset=UTF-8' },
      body: new URLSearchParams({ data: query }),
      signal: AbortSignal.timeout(210000)
    });
    if (!response.ok) throw new Error(`${endpoint}: HTTP ${response.status}`);
    const result = await response.json();
    if (!Array.isArray(result.elements)) throw new Error(`${endpoint}: invalid Overpass response`);
    data = result;
    console.log(`Downloaded ${data.elements.length} river segments from ${endpoint}`);
    break;
  } catch (error) {
    lastError = error;
    console.warn(String(error));
  }
}
if (!data) throw new Error(`All Overpass endpoints failed: ${lastError}`);

const normalize = value => String(value || '').normalize('NFD').replace(/\\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const aliases = new Map(items.map(item => [normalize(item.name), item.name]));
aliases.set(normalize('Tisza'), 'Tisa');
aliases.set(normalize('Ipoly'), 'Ipeľ');
aliases.set(normalize('Hernád'), 'Hornád');
aliases.set(normalize('Sajó'), 'Slaná');

const grouped = new Map();
for (const element of data.elements) {
  if (element.type !== 'way' || !Array.isArray(element.geometry) || element.geometry.length < 2) continue;
  const tags = element.tags || {};
  const tagNames = [tags.name, tags['name:sk'], tags.official_name, tags.alt_name, tags['name:hu']].filter(Boolean);
  const matchedName = tagNames.map(value => aliases.get(normalize(value))).find(Boolean);
  if (!matchedName) continue;
  const coordinates = element.geometry.map(point => [point.lon, point.lat]);
  if (!grouped.has(matchedName)) grouped.set(matchedName, []);
  grouped.get(matchedName).push(coordinates);
}
const missing = items.map(item => item.name).filter(name => !grouped.has(name));
if (missing.length) {
  throw new Error(`OSM did not return geometry for ${missing.length}/${items.length} rivers: ${missing.join(', ')}. No incomplete file was written.`);
}
const features = items.map(item => {
  const lines = grouped.get(item.name);
  return {
    type: 'Feature',
    properties: { name: item.name, objectid: item.number, source: '© OpenStreetMap contributors' },
    geometry: lines.length === 1
      ? { type: 'LineString', coordinates: lines[0] }
      : { type: 'MultiLineString', coordinates: lines }
  };
});
const collection = {
  type: 'FeatureCollection',
  name: 'Slovakia rivers',
  attribution: '© OpenStreetMap contributors',
  features
};
await fs.mkdir('geodata', { recursive: true });
await fs.writeFile('geodata/slovakia-rivers.geojson', JSON.stringify(collection));
console.log(`Saved local geometry for all ${features.length} rivers; ${data.elements.length} OSM river segments processed.`);
