// Web Mercator tile addresses. Geometry is rebased in metres around each page.
export const pageSize = 512;
export const zooms = [7, 10, 12, 14];
export const circumference = 2 * Math.PI * 6371000;
export const geoAt = (u, v) => [360 * u - 180, (Math.atan(Math.sinh(Math.PI * (1 - 2 * v))) * 180) / Math.PI];
export function pageFrame(z, x, y) {
  const n = 2 ** z,
    [lon, lat] = geoAt((x + 0.5) / n, (y + 0.5) / n);
  return {z, x, y, n, lon, lat, side: (circumference * Math.cos((lat * Math.PI) / 180)) / n};
}
export function wrapTile(i, n) {
  return ((i % n) + n) % n;
}
export function idOf(z, x, y) {
  return z + '/' + wrapTile(x, 2 ** z) + '/' + y;
}
export function parseCoordinate(query) {
  const m = /^\s*([+-]?\d+(?:\.\d+)?)\s*[,，]\s*([+-]?\d+(?:\.\d+)?)\s*$/.exec(query);
  if (!m) return null;
  const lat = Number(m[1]),
    lon = Number(m[2]);
  return Math.abs(lat) <= 90 && Math.abs(lon) <= 180 ? {lon, lat} : null;
}
export function siteAt(lon, lat, name, kind = '坐标', distance = 2700, lift = 0) {
  return {
    id: 'point',
    lon,
    lat,
    name,
    kind,
    en:
      Math.abs(lat).toFixed(4) +
      '°' +
      (lat < 0 ? 'S' : 'N') +
      ' · ' +
      Math.abs(lon).toFixed(4) +
      '°' +
      (lon < 0 ? 'W' : 'E'),
    pose: [distance, -19, 51, lift],
    detail: '拖动查看周边，右拖改变俯仰。点击地表可读取此处高程。',
  };
}
export function placeFromFeature({geometry, properties: p}) {
  if (!p || geometry?.type !== 'Point' || !p.name) return null;
  const [lon, lat] = geometry.coordinates;
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180)
    return null;
  const d =
    {country: 800000, state: 160000, city: 8400, district: 4100, locality: 2300, house: 800, street: 1500}[
      p.type
    ] || 2900;
  return siteAt(
    lon,
    lat,
    p.name,
    [p.city, p.country].filter((v) => v && v !== p.name).join(' · ') || '地名',
    d,
    d < 1300 ? 28 : 0,
  );
}
