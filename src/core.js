export function uvFor(x,y,z){return [((Math.atan2(z,x)/(2*Math.PI)+.5)%1+1)%1, .5-Math.asin(Math.max(-1,Math.min(1,y)))/Math.PI]}
export function rotate(x,y,z,yaw,pitch){let c=Math.cos(pitch),s=Math.sin(pitch);let a=y*c-z*s,b=y*s+z*c;c=Math.cos(yaw);s=Math.sin(yaw);return [x*c+b*s,a,-x*s+b*c]}
export function discoveryAnchors(raster, width, height) {
  const padding = new Uint16Array(raster.length);
  const anchors = new Map();
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = y * width + x;
      const id = raster[i];
      if (!id) continue;
      const left = x > 0 && raster[i - 1] === id ? padding[i - 1] : 0;
      const above = y > 0 && raster[i - width] === id ? padding[i - width] : 0;
      padding[i] = 1 + Math.min(left, above);
    }
  }
  for (let y = height - 1; y >= 0; y--) {
    for (let x = width - 1; x >= 0; x--) {
      const i = y * width + x;
      const id = raster[i];
      if (!id) continue;
      const right = x + 1 < width && raster[i + 1] === id ? padding[i + 1] : 0;
      const below = y + 1 < height && raster[i + width] === id ? padding[i + width] : 0;
      padding[i] = Math.min(padding[i], 1 + Math.min(right, below));
      const current = anchors.get(id);
      if (current === undefined || padding[i] > padding[current]) anchors.set(id, i);
    }
  }
  return new Map([...anchors].map(([id, i]) => [id, {i, inset: padding[i]}]));
}
export function pick(x,y,radius,yaw,pitch,raster,meta){let a=x/radius,b=y/radius,q=a*a+b*b;if(q>1)return null;let v=uvFor(...rotate(a,b,Math.sqrt(1-q),yaw,pitch));let ix=Math.min(meta.width-1,Math.floor(v[0]*meta.width)),iy=Math.min(meta.height-1,Math.floor(v[1]*meta.height));return meta.countries[raster[iy*meta.width+ix]]||null}
export function validateSave(v){if(!v||v.schemaVersion!==1||!Array.isArray(v.discoveredIds)||v.discoveredIds.length>1000||!v.discoveredIds.every(x=>typeof x==='string'&&/^\d{1,4}$/.test(x)))throw Error('存档格式不兼容');return {schemaVersion:1,discoveredIds:[...new Set(v.discoveredIds)]}}
