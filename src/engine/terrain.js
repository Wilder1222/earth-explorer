// Cube face orientation: coordinates in [-1,1], X east at lon 0, Y north, Z east at lon 90.
export const FACES=['px','nx','py','ny','pz','nz'];
export function cubeDirection(face,u,v){const p={px:[1,v,-u],nx:[-1,v,u],py:[u,1,-v],ny:[u,-1,v],pz:[u,v,1],nz:[-u,v,-1]}[face];if(!p)throw Error('invalid face');const n=Math.hypot(...p);return p.map(x=>x/n)}
export function sampleDirection(face,level,x,y,i,j,size=65){if(!Number.isInteger(level)||level<0||level>12||!Number.isInteger(size)||size<2)throw Error('invalid tile');const n=2**level;if(![x,y,i,j].every(Number.isInteger)||x<0||y<0||x>=n||y>=n||i<0||j<0||i>=size||j>=size)throw Error('invalid index');return cubeDirection(face,-1+2*(x+i/(size-1))/n,-1+2*(y+j/(size-1))/n)}
export function lonLat(dir){return [Math.atan2(dir[2],dir[0])*180/Math.PI,Math.asin(Math.max(-1,Math.min(1,dir[1])))*180/Math.PI]}
export function visualRadius(height,{radius=1,exaggeration=25,earthRadius=6371000}={}){if(!Number.isFinite(height)||!Number.isFinite(exaggeration)||exaggeration<0||radius<=0||earthRadius<=0)throw Error('invalid height');return radius*(1+height*exaggeration/earthRadius)}
export function createTile({face,level,x,y,size=65,heights,exaggeration=25}){if(heights.length!==size*size)throw Error('height count');const positions=new Float32Array(size*size*3),indices=new Uint32Array((size-1)**2*6);for(let j=0;j<size;j++)for(let i=0;i<size;i++){const k=j*size+i,d=sampleDirection(face,level,x,y,i,j,size),r=visualRadius(heights[k],{exaggeration});positions.set(d.map(v=>v*r),k*3)}let k=0;for(let j=0;j<size-1;j++)for(let i=0;i<size-1;i++){const a=j*size+i,b=a+1,c=a+size,d=c+1;indices.set([a,b,c,b,d,c],k);k+=6}return {positions,indices,scientificHeights:Float32Array.from(heights)}}
export function sampleRaster(data,width,height,lon,lat){if(data.length!==width*height||!Number.isFinite(lon)||!Number.isFinite(lat))throw Error('invalid raster');const u=((lon+180)%360+360)%360/360*width-.5,v=(90-Math.max(-90,Math.min(90,lat)))/180*height-.5;const x=Math.floor(u),y=Math.floor(v),fx=u-x,fy=v-y;const at=(i,j)=>data[Math.max(0,Math.min(height-1,j))*width+(i%width+width)%width];return (at(x,y)*(1-fx)+at(x+1,y)*fx)*(1-fy)+(at(x,y+1)*(1-fx)+at(x+1,y+1)*fx)*fy}

export function faceFor([x, y, z]) {
  const [ax, ay, az] = [Math.abs(x), Math.abs(y), Math.abs(z)];
  if (ax >= ay && ax >= az) return x > 0 ? ['px', -z / ax, y / ax] : ['nx', z / ax, y / ax];
  if (ay >= az) return y > 0 ? ['py', x / ay, -z / ay] : ['ny', x / ay, z / ay];
  return z > 0 ? ['pz', x / az, y / az] : ['nz', -x / az, y / az];
}

export function tileKey({face, level, x, y}) {
  return `${face}/${level}/${x}/${y}`;
}

export function tilePoint(tile, u, v) {
  const n = 2 ** tile.level;
  return cubeDirection(tile.face, -1 + 2 * (tile.x + u) / n, -1 + 2 * (tile.y + v) / n);
}

export function childrenOf({face, level, x, y}) {
  const u = x * 2;
  const v = y * 2;
  return [
    {face, level: level + 1, x: u, y: v}, {face, level: level + 1, x: u + 1, y: v},
    {face, level: level + 1, x: u, y: v + 1}, {face, level: level + 1, x: u + 1, y: v + 1}
  ];
}

const EDGE_PROBES = [[-.0001, .5], [1.0001, .5], [.5, -.0001], [.5, 1.0001]];

export function balancedTiles(shouldSplit, maxLevel) {
  const leaves = new Map();
  const split = new Set();
  function visit(tile) {
    const key = tileKey(tile);
    if (tile.level < maxLevel && shouldSplit(tile)) {
      split.add(key);
      childrenOf(tile).forEach(visit);
    } else {
      leaves.set(key, tile);
    }
  }
  for (const face of FACES) visit({face, level: 0, x: 0, y: 0});

  function at(direction) {
    const [face, u, v] = faceFor(direction);
    for (let level = 0; level <= maxLevel; level++) {
      const n = 2 ** level;
      const x = Math.min(n - 1, Math.floor((u + 1) * n / 2));
      const y = Math.min(n - 1, Math.floor((v + 1) * n / 2));
      const leaf = leaves.get(tileKey({face, level, x, y}));
      if (leaf) return leaf;
    }
    throw Error('Terrain quadtree coverage gap');
  }
  const neighbors = tile => EDGE_PROBES.map(([u, v]) => at(tilePoint(tile, u, v)));
  let replacements;
  do {
    replacements = new Set();
    for (const leaf of leaves.values()) {
      for (const neighbor of neighbors(leaf)) {
        if (leaf.level > neighbor.level + 1) replacements.add(neighbor);
      }
    }
    for (const tile of replacements) {
      const key = tileKey(tile);
      leaves.delete(key);
      split.add(key);
      for (const child of childrenOf(tile)) leaves.set(tileKey(child), child);
    }
  } while (replacements.size);

  return {leaves: [...leaves.values()], split, neighbors};
}

// Eliminate fine-side T-junctions in the index buffer. Even edge samples
// already match the coarse coordinates, including across cube faces.
export function stitchIndices(indices, size, edgeMask) {
  if (!edgeMask) return new Uint16Array(indices);
  const stitched = [];
  function collapse(index) {
    const x = index % size;
    const y = Math.floor(index / size);
    if (y % 2 && ((x === 0 && (edgeMask & 1)) || (x === size - 1 && (edgeMask & 2)))) {
      return index - size;
    }
    if (x % 2 && ((y === 0 && (edgeMask & 4)) || (y === size - 1 && (edgeMask & 8)))) {
      return index - 1;
    }
    return index;
  }
  for (let i = 0; i < indices.length; i += 3) {
    const a = collapse(indices[i]);
    const b = collapse(indices[i + 1]);
    const c = collapse(indices[i + 2]);
    if (a !== b && b !== c && a !== c) stitched.push(a, b, c);
  }
  return Uint16Array.from(stitched);
}
