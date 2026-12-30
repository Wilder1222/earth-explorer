import test from 'node:test';import assert from 'node:assert/strict';import {createHash,webcrypto} from 'node:crypto';import {makeAssetProvider} from '../src/assets.js';import {FACES,cubeDirection,sampleDirection,createTile,visualRadius,sampleRaster} from '../src/engine/terrain.js';
import {balancedTiles, stitchIndices, tilePoint, faceFor} from '../src/engine/terrain.js';
const bytes=Buffer.from('{"ok":true}'),sha256=createHash('sha256').update(bytes).digest('hex'),manifest={schemaVersion:1,assets:{a:{file:'a',pack:'p',bytes:bytes.length,sha256}}};
const pack={a:bytes.toString('base64')};
test('asset adapters give identical bytes, deduplicate in-flight packs, isolate callers',async()=>{let calls=0;const o=makeAssetProvider({manifest,mode:'offline',loadPack:async()=>{calls++;return pack},digest:webcrypto.subtle});const w=makeAssetProvider({manifest,mode:'web',fetcher:async()=>new Response(bytes),digest:webcrypto.subtle});const [a,b]=await Promise.all([o.loadBinary('a'),o.loadBinary('a')]);assert.equal(calls,1);assert.deepEqual(a,b);assert.deepEqual(a,await w.loadBinary('a'));new Uint8Array(a)[0]=0;assert.deepEqual(await o.loadJSON('a'),{ok:true});o.release('a');await o.loadJSON('a');assert.equal(calls,2)});
test('asset missing and corrupt rejected; retry succeeds',async()=>{let n=0;const a=makeAssetProvider({manifest,mode:'offline',loadPack:async()=>++n===1?{a:Buffer.alloc(bytes.length).toString('base64')}:pack,digest:webcrypto.subtle});await assert.rejects(a.loadBinary('missing'),/未知/);await assert.rejects(a.loadBinary('a'),/校验/);assert.deepEqual(await a.loadJSON('a'),{ok:true});});
test('cube face centres, shared neighbouring tile samples and cross-face edges',()=>{const axes=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]];for(let i=0;i<6;i++)assert.ok(cubeDirection(FACES[i],0,0).every((v,j)=>v===axes[i][j]));for(const face of FACES)for(let j=0;j<65;j++)assert.deepEqual(sampleDirection(face,2,0,1,64,j),sampleDirection(face,2,1,1,0,j));for(let j=0;j<65;j++){assert.deepEqual(sampleDirection('px',0,0,0,64,j),sampleDirection('nz',0,0,0,0,j))}});
test('all 24 cube face edges pair exactly in reverse or same order',()=>{const edges=[];for(const face of FACES){const p=(i,j)=>sampleDirection(face,0,0,0,i,j,9).map(x=>Math.abs(x)<1e-12?0:x);edges.push(...[Array.from({length:9},(_,i)=>p(i,0)),Array.from({length:9},(_,i)=>p(i,8)),Array.from({length:9},(_,i)=>p(0,i)),Array.from({length:9},(_,i)=>p(8,i))].map(e=>JSON.stringify([JSON.stringify(e),JSON.stringify([...e].reverse())].sort())))}const counts=new Map();for(const e of edges)counts.set(e,(counts.get(e)||0)+1);assert.equal(counts.size,12);for(const n of counts.values())assert.equal(n,2)});
test('tile geometry outward winding, scientific heights unchanged',()=>{for(const face of FACES){const t=createTile({face,level:0,x:0,y:0,size:3,heights:new Float32Array(9).fill(1000)});assert.equal(t.indices.length,24);assert.equal(t.scientificHeights[4],1000);assert.ok(Math.abs(Math.hypot(...t.positions.slice(12,15))-visualRadius(1000))<1e-6);const [a,b,c]=[...t.indices.slice(0,3)].map(i=>Array.from(t.positions.slice(3*i,3*i+3)));const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]);const cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];assert.ok(cross.reduce((s,x,i)=>s+x*a[i],0)>0,face)}});
test('raster seam wraps, latitude clamped',()=>{const d=new Float32Array([10,20,30,40,50,60,70,80]);assert.equal(sampleRaster(d,4,2,-180,0),sampleRaster(d,4,2,180,0));assert.equal(sampleRaster(d,4,2,-135,90),10);assert.equal(sampleRaster(d,4,2,-135,-90),50)});

test('asymmetric refinement balances each of the six faces and round-trips face coordinates', () => {
  for (const face of FACES) {
    const tree = balancedTiles(tile => tile.face === face && tile.x === 0 && tile.y === 0, 4);
    assert(tree.leaves.some(tile => tile.face === face && tile.level === 4));
    assert(tree.leaves.some(tile => tile.face !== face && tile.level >= 3));
    for (const leaf of tree.leaves) {
      const [key, u, v] = faceFor(tilePoint(leaf, .5, .5));
      assert.equal(key, leaf.face);
      assert.ok(Math.abs(u - (-1 + 2 * (leaf.x + .5) / 2 ** leaf.level)) < 1e-12);
      assert.ok(Math.abs(v - (-1 + 2 * (leaf.y + .5) / 2 ** leaf.level)) < 1e-12);
      for (const neighbor of tree.neighbors(leaf)) {
        assert.ok(Math.abs(leaf.level - neighbor.level) <= 1);
      }
    }
  }
});

test('shared even edge vertices match through a 2:1 cube-face seam', () => {
  const size = 9;
  const field = ([x, y, z]) => (x * x + y - z) * 1900;
  const coarse = {face: 'nz', level: 0, x: 0, y: 0};
  const fine = {face: 'px', level: 1, x: 1, y: 0};
  function grid(tile) {
    const heights = Float32Array.from({length: size ** 2}, (_, index) => {
      const direction = tilePoint(tile, index % size / (size - 1), Math.floor(index / size) / (size - 1));
      return field(direction);
    });
    return createTile({...tile, size, heights}).positions;
  }
  const a = grid(coarse);
  const b = grid(fine);
  for (let j = 0; j < size; j += 2) {
    const lo = j / 2 * size * 3;
    const edge = (j * size + size - 1) * 3;
    for (let axis = 0; axis < 3; axis++) {
      assert.equal(b[edge + axis], a[lo + axis]);
    }
  }
});

test('all four stitched mesh edges remove odd T-junction indices', () => {
  const size = 9;
  const {indices} = createTile({face: 'px', level: 0, x: 0, y: 0, size, heights: new Float32Array(size ** 2)});
  const stitched = stitchIndices(indices, size, 15);
  const used = new Set(stitched);
  for (let i = 0; i < size; i++) {
    for (const index of [i, (size - 1) * size + i, i * size, i * size + size - 1]) {
      assert.equal(used.has(index), i % 2 === 0);
    }
  }
  assert.equal(stitched.length, indices.length - ((size - 1) / 2) * 4 * 3);
});
