import {plateTexture, studioMesh, tintPaint} from './atelier.js';
import {modelArea} from './world-sites.js';
import {miniatureShadow} from './miniature-shadow.js';
import * as T from 'three';
import {bilinear, smooth, mix, wrap, RAD, clamp} from './stream.js';
import {relative, unpack} from './fields.js';
import {readSubject} from './subjects.js';

const M = 111195;
function groundImage(grid, n, reef, land) {
  const {pixels, side} = plateTexture(grid, n, reef, land);
  const tex = new T.DataTexture(pixels, side, side, T.RGBAFormat);
  tex.minFilter = tex.magFilter = T.LinearFilter;
  tex.unpackAlignment = 1;
  tex.needsUpdate = true;
  return tex;
}

// Each landmark uses a metric group origin so even very large reserves can
// retain centimetre-scale cornices. Terrain is uploaded to the planet itself.
export function readEdition(raw, record, palette, extra = null, subject = null) {
  const view = new DataView(raw),
    uint = (i) => view.getUint32(i, true),
    short = (i) => view.getInt16(i, true);
  const n = uint(4),
    ng = uint(8),
    nv = uint(12),
    nf = uint(16);
  const offset = 24 + n * n * 2,
    vertices = offset + 12 * ng,
    faces = vertices + 6 * nv,
    paint = faces + 12 * nf;
  if (
    view.getUint32(0) !== 0x45453039 ||
    n !== record.n ||
    nf !== record.triangles ||
    uint(20) !== record.coarse ||
    paint + nf !== raw.byteLength
  )
    throw Error('Invalid edition ' + record.id);
  const grid = subject?.grid ?? Int16Array.from({length: n * n}, (_, i) => short(24 + 2 * i));
  const texture = groundImage(grid, n, record.reef, extra?.cover);
  const east = M * Math.cos(record.y * RAD);
  const groups = Array.from({length: ng}, (_, j) => {
    const o = offset + j * 12,
      x = view.getFloat32(o, true),
      z = view.getFloat32(o + 4, true);
    return {
      x,
      z,
      lon: record.x + x / east,
      lat: record.y - z / M,
      start: view.getFloat32(o + 8, true),
      base: 0,
    };
  });
  const covered = new Set(subject ? record.subject.skip : []);
  for (let i = 0; i < record.structures; i++) {
    const g = groups[i];
    if (modelArea(g.lon, g.lat)) covered.add(i);
  }
  const owner = new Uint16Array(nv);
  for (const [j, g] of groups.entries()) owner.fill(j, g.start, groups[j + 1]?.start ?? nv);
  const heroFaces = subject?.nf || 0;
  const total = nf + (extra?.nf || 0) + heroFaces,
    extraCoarse = (extra?.coarse || 0) + heroFaces;
  const paintBook = palette.map((rgb, k) =>
    tintPaint(
      rgb,
      k <= 6 || k === 16 || k === 17
        ? record.photo?.wall
        : k >= 7 && k <= 14
          ? record.photo?.roof
          : k >= 24 && k <= 32
            ? record.photo?.stone
            : null,
    ),
  );
  const coords = new Float32Array(9 * total),
    rgb = new Uint8Array(9 * total),
    group = new Uint16Array(total * 3),
    kind = new Uint8Array(total * 3);
  const lots = new Set();
  const bin = (x, z) => Math.floor(x / 6) * 65536 + Math.floor(z / 6);
  for (let j = 0; j < nf * 3; j++) {
    const i = j + (j >= 3 * record.coarse ? extraCoarse * 3 : 0);
    const index = uint(faces + 4 * j),
      g = owner[index],
      a = vertices + index * 6,
      code = view.getUint8(paint + Math.floor(j / 3));
    if (index >= nv || code >= palette.length) throw Error('Invalid vertex or paint index');
    if (subject && g === record.subject.replaceBase) continue;
    coords[3 * i] = groups[g].x + short(a) / 32;
    coords[3 * i + 1] = short(a + 2) / 32;
    coords[3 * i + 2] = groups[g].z + short(a + 4) / 32;
    rgb.set(paintBook[code], 3 * i);
    group[i] = g;
    kind[i] =
      g >= record.structures
        ? 2
        : extra?.dressed.has(g)
          ? 5
          : code <= 6 || code === 16 || code === 17 || code === 20
            ? 1
            : 0;
    if (g < record.structures) lots.add(bin(coords[3 * i], coords[3 * i + 2]));
  }
  if (extra) {
    extra.append({coords, rgb, group, kind}, groups.length, nf + heroFaces, record.coarse);
    for (const g of extra.groups)
      groups.push({...g, lon: record.x + g.x / east, lat: record.y - g.z / M, base: 0});
  }
  if (subject) {
    const {x, z} = subject;
    subject.append({coords, rgb, group, kind}, groups.length, record.coarse + extraCoarse - heroFaces);
    groups.push({x, z, lon: record.x + x / east, lat: record.y - z / M, base: 0});
  }
  if (covered.size) {
    const parents = groups.map((g, i) => g.parent ?? i);
    for (let i = 0; i < group.length; i++) {
      if (covered.has(parents[group[i]])) coords.fill(0, i * 3, i * 3 + 3);
    }
  }
  const geo = new T.BufferGeometry();
  const base = new T.BufferAttribute(new Float32Array(total * 3), 1).setUsage(T.DynamicDrawUsage);
  geo.setAttribute('position', new T.BufferAttribute(coords, 3));
  geo.setAttribute('pigment', new T.BufferAttribute(rgb, 3, true));
  geo.setAttribute('kind', new T.BufferAttribute(kind, 1));
  geo.setAttribute('base', base);
  return {
    record,
    grid,
    texture,
    groups,
    group,
    geo,
    base,
    east,
    lots,
    bin,
    stamp: '',
    cover: extra?.cover,
    total,
    coarse: record.coarse + extraCoarse,
  };
}

function artisan(sun, shading) {
  return new T.ShaderMaterial({
    side: T.DoubleSide,
    uniforms: {
      sun,
      ...shading,
      closeDetail: {value: 1},
      facadeStyle: {value: new T.Vector4()},
      growth: {value: 1},
    },
    vertexShader: `attribute vec3 pigment;attribute float kind,base;
  uniform float growth; varying vec3 ink,pt;varying float category; varying vec3 surfacePt;
  void main(){
    ink=pigment;category=kind;pt=position;
    vec3 p=position;
    p.y=base+min(0.,p.y)+max(0.,p.y)*growth-1.2*(1.-growth);
    surfacePt=(modelMatrix*vec4(p,1.)).xyz;gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
  }`,
    fragmentShader:
      miniatureShadow +
      `uniform mat4 modelMatrix;uniform vec3 sun; uniform vec4 facadeStyle;uniform float closeDetail; varying vec3 ink,pt;varying float category; varying vec3 surfacePt;
  void main(){
    vec3 n=normalize(cross(dFdx(pt),dFdy(pt)));
    float key=max(0.,dot(n,sun));
    float line=dot(pt.xz,vec2(.53,.91));
    float dry=sin(line*2.+pt.y*.49+sin(line*.2))*.018+sin(pt.y*.39+line*.21)*.013;
    vec3 c=ink+dry; float glazing=0.;
    if(category>2.5&&category<3.5&&closeDetail<1.){
      float paper=fract(52.982*fract(dot(gl_FragCoord.xy,vec2(.06711,.005837))));
      if(paper>closeDetail)discard;
    }
    vec2 bay=vec2(dot(pt.xz,normalize(vec2(n.z,-n.x)+.00001)),pt.y)/facadeStyle.xy;
    vec2 aa=clamp(fwidth(bay)*.67,.006,.19);
    float focus=1.-smoothstep(.24,.85,max(aa.x,aa.y)*3.1);
    vec2 uv=fract(bay)-.5,q=abs(uv);
    float night=1.-smoothstep(-.15,.22,sun.y);
    float shade=smoothstep(.49,1.41,pt.y);
    float tiles=1.-smoothstep(.19,.48,fwidth(line));
    if((category>.5&&category<1.5&&abs(n.y)<.12)||(category>6.5&&category<7.5&&abs(n.y)<.5)){
      float arc=length(vec2(uv.x,max(0.,uv.y-.058)));
      float shape=max(q.x,max(-uv.y*.77,mix(uv.y*.8,arc,facadeStyle.z)));
      float w=max(aa.x,aa.y);
      float frame=1.-smoothstep(.213-w,.225+w,shape);
      float pane=1.-smoothstep(.154-w,.172+w,shape);
      float bars=1.-smoothstep(.009,.019+w,min(q.x,abs(uv.y-.012)));
      vec3 trim=mix(vec3(.97,.902,.728),vec3(.48,.195,.09),facadeStyle.w);
      float sill=(1.-smoothstep(.21,.29,q.x))*(1.-smoothstep(.021,.028+w,abs(uv.y+.281)));
      float band=smoothstep(.425-w,.47+w,q.y);
      vec3 deep=mix(vec3(.145,.208,.215),vec3(.22,.346,.35),uv.y+.47);
      vec3 fill=mix(deep,trim,.64*bars);
      c=mix(c,trim,focus*shade*max(.6*frame,max(.8*sill,.47*band)));
      glazing=focus*shade*pane*(1.-bars);
      c=mix(c,fill,focus*shade*pane*.94);
      c*=.78+.22*smoothstep(0.,2.3,pt.y);
    }else if((category<.5||category>7.5)&&n.y>.24){
      float rows=sin(pt.z*15.4+sin(.71*pt.x));
      float ribs=sin(pt.x*23.+sin(.55*pt.z));
      float mottled=sin(line*.91+sin(pt.z*.77))*sin(pt.x*1.17+pt.z*.3);
      c*=.99+.041*mottled+tiles*(rows*.031+ribs*.036);
    }else if(category>5.5&&category<6.5){
      float streak=pt.y*7.+sin(line*.86)*.68;
      float grain=sin(streak+sin(line*1.78))*.016+sin(line*4.7+pt.y)*.017;
      c+=grain*tiles+.025*sin(line*.52+sin(pt.y*1.3));
    }else if(category>1.5&&category<2.5){
      float grain=.5+.5*sin(.8*pt.y+sin(line*.45));
      c+=vec3(.078,.068,.058)*grain+.11*n.y;
    }
    c*=vec3(.56,.62,.70)+vec3(.57,.5,.37)*key+.088*n.y;
    writeSurface(n,mix(.74,.22,glazing),0.);
    gl_FragColor=vec4(c*washShadow(surfacePt,n,sun)*mix(1.,.39,night),1.);
  }`,
  });
}

export async function createEditions(scene, assets, fields, sun, redraw) {
  const [{records, colors}, relief, atelier, studies] = await Promise.all([
    assets.loadJSON('editions/index.json'),
    assets.loadJSON('editions/relief.json'),
    assets.loadJSON('atelier/index.json'),
    assets.loadJSON('subjects/index.json'),
  ]);
  const studios = new Map(atelier.rows.map((r) => [r.id, r]));
  const subjects = new Map(studies.rows.map((r) => [r.id, r]));
  const pigment = studies.palette.map((c) => c.match(/../g).map((v) => parseInt(v, 16)));
  const atelierPalette = atelier.palette.map((c) => c.match(/../g).map((v) => parseInt(v, 16)));
  for (const r of records) {
    const studio = studios.get(r.id);
    if (!studio) throw Error('Missing studio ' + r.id);
    Object.assign(r, relief[r.id], {
      studio,
      subject: subjects.get(r.id),
      photo: atelier.references[studio.paint],
    });
  }
  const catalog = new Map(records.map((r) => [r.id, r])),
    palette = colors.map((c) => c.match(/../g).map((v) => parseInt(v, 16)));
  const cache = new Map(),
    loading = new Set(),
    failed = new Map(),
    empty = groundImage([0], 1);
  const area = new T.Vector4(),
    tint = new T.Vector3(),
    uniforms = {
      editionDem: {value: empty},
      editionArea: {value: area},
      editionTint: {value: tint},
      landHalf: {value: 1},
      foliageTint: {value: new T.Vector4()},
    };
  const mat = artisan(sun, fields.shading),
    pos = new T.Vector3(),
    basePos = new T.Vector3();
  let current = null,
    alpha = 0,
    previous = 0,
    closed = false,
    revision = 0;
  function remove(page) {
    if (page.mesh) scene.remove(page.mesh);
    page.geo.dispose();
    page.texture.dispose();
  }
  async function fetchPage(r) {
    if (
      !r ||
      cache.has(r.id) ||
      loading.has(r.id) ||
      loading.size >= 3 ||
      performance.now() < failed.get(r.id)
    )
      return;
    const key = 'editions/' + r.id + '.gz';
    const extension = 'atelier/' + r.id + '.gz';
    const study = 'subjects/' + r.id + '.gz';
    loading.add(r.id);
    try {
      const [bytes, detail, relief] = await Promise.all(
        (r.subject ? [key, extension, study] : [key, extension]).map(async (id) =>
          unpack(await assets.loadBinary(id)),
        ),
      );
      if (closed) return;
      const page = readEdition(
        bytes,
        r,
        palette,
        studioMesh(detail, r, atelierPalette),
        relief ? readSubject(relief, r, pigment) : null,
      );
      if (page.total) {
        page.mesh = new T.Mesh(page.geo, mat);
        page.mesh.frustumCulled = false;
        page.mesh.visible = false;
        page.mesh.layers.enable(1);
        scene.add(page.mesh);
      }
      cache.set(r.id, page);
      failed.delete(r.id);
      if (cache.size > 5) {
        const drop = [...cache.values()].find((v) => v !== current);
        cache.delete(drop.record.id);
        remove(drop);
      }
    } catch (error) {
      console.warn(key, error);
      failed.set(r.id, performance.now() + 16000);
    } finally {
      assets.release(key);
      assets.release(extension);
      if (r.subject) assets.release(study);
      loading.delete(r.id);
      if (!closed) redraw();
    }
  }
  function find(s, prefer) {
    if (!s || s.d > 165000) return null;
    let score = Infinity,
      match = null;
    for (const r of records) {
      const dy = Math.abs(s.lat - r.y) * M;
      if (dy > r.half * 0.94 || s.d > Math.max(19000, r.half * 7)) continue;
      const dx = wrap(s.lon - r.x) * Math.cos(r.y * RAD) * M;
      const dist = Math.hypot(dx, dy);
      if (dist >= r.half * 0.94) continue;
      if (r.id === prefer) return r;
      const rank = dist * (current?.record === r ? 0.84 : 1);
      if (rank < score) {
        match = r;
        score = rank;
      }
    }
    return match;
  }
  function height(lon, lat, h) {
    if (!current || alpha <= 0) return h;
    const {
      grid,
      east,
      record: {x, y, n, half},
    } = current;
    const u = (wrap(lon - x) * east) / half,
      v = ((y - lat) * M) / half;
    const blend = alpha * (1 - smooth(0.76, 0.997, Math.max(Math.abs(u), Math.abs(v))));
    if (blend <= 0) return h;
    const factor = ((n - 1) / n) * 0.5;
    return mix(h, bilinear(grid, n, n, 0.5 + u * factor, 0.5 + v * factor) * 0.25, blend);
  }
  function habitat(lon, lat) {
    if (!current?.cover || alpha < 0.5) return 0;
    const {record: r, east} = current,
      {cells, half} = r.studio;
    const u = (wrap(lon - r.x) * east) / half,
      v = ((r.y - lat) * M) / half;
    if (Math.max(Math.abs(u), Math.abs(v)) > 0.89) return 0;
    return current.cover[
      Math.round((u + 1) * 0.5 * (cells - 1)) + cells * Math.round((v + 1) * 0.5 * (cells - 1))
    ];
  }
  function blocked(lon, lat) {
    if (!current || alpha < 0.4) return false;
    const {lots, bin, record: r, east} = current;
    const x = wrap(lon - r.x) * east,
      z = (r.y - lat) * M,
      mask = r.subject?.mask;
    return !!(mask && Math.hypot(x - mask[0], z - mask[1]) < mask[2]) || lots.has(bin(x, z));
  }
  function cover(lon, lat) {
    if (!current) return 0;
    const {record: r, east} = current;
    const mask = r.subject?.mask;
    if (mask && Math.hypot(wrap(lon - r.x) * east - mask[0], (r.y - lat) * M - mask[1]) <= mask[2])
      return alpha;
    if (!r.structures) return 0;
    return alpha * (1 - smooth(0.98, 1.055, Math.hypot(wrap(lon - r.x) * east, (r.y - lat) * M) / r.r));
  }
  function prepare(s, now, pre, info) {
    const on = s.style === 'mini' || s.style === 'depth';
    const target = on && find(s, s.editionId);
    if (on && pre) fetchPage(find(pre, s.editionId));
    fetchPage(target);
    if (current?.mesh) current.mesh.visible = false;
    const dt = Math.min(90, Math.max(12, now - previous));
    previous = now;

    const wanted = target && cache.get(target.id);
    if (current && current !== wanted) {
      alpha = on ? Math.max(0, alpha - dt / 310) : 0;
      if (!alpha) {
        current = null;
        revision++;
      }
    }
    if (wanted && !current) {
      current = wanted;
      revision++;
      cache.delete(target.id);
      cache.set(target.id, wanted);
    }
    if (current === wanted && current) alpha = Math.min(1, alpha + dt / 540);
    if (alpha > 0 && alpha < 1) info.fading = true;
    const step = revision * 1e5 + Math.round(alpha * 100);
    info.heightRevision += step;
    info.revision += revision * 1e5 + (alpha >= 0.4 ? 1e4 : 0) + (alpha === 1 ? 2e4 : 0);
    area.set(0, 0, 1, 0);
    tint.set(0, 0, 0);
    uniforms.editionDem.value = current?.texture || empty;
    info.editionIdLoaded = current?.record.id || 0;
    info.subjectFaces = current?.record.subject?.faces || 0;
    info.subjectType = current?.record.subject?.type || '';
    info.editionFade = alpha;
    info.editionCache = cache.size;
    info.editionError = !!target && failed.has(target.id);
    if (!current) return;
    const rec = current.record;
    relative(s, rec.x, rec.y, 0, pos);
    area.set(pos.x, pos.z, rec.half, alpha);
    uniforms.landHalf.value = rec.studio.half;
    const color = rec.photo?.leaf || rec.photo?.stone;
    if (color) uniforms.foliageTint.value.set(color[0] / 255, color[1] / 255, color[2] / 255, 0.19);
    else uniforms.foliageTint.value.w = 0;
    info.ornaments = rec.studio.openings;
    info.studioFacades = rec.studio.facades;
    info.coverCells = rec.studio.cells;
    info.photoKey = rec.studio.paint;
    info.landforms = rec.studio.forms;
    tint.set(
      Number(rec.profile === 'granite' || rec.profile === 'alpine'),
      Number(rec.profile === 'ochre'),
      Number(rec.profile === 'marine' || rec.profile === 'coast'),
    );
    info.editionBuildings = rec.structures;
    info.editionRocks = rec.rocks;
  }
  function update(s, scale, info) {
    if (!current?.mesh || s.style !== 'mini') return;
    const {record: r, mesh, groups, group, base} = current;
    mesh.visible = true;
    mesh.position.copy(pos);
    mat.uniforms.growth.value = alpha;
    const style = r.studio.type;
    const cadence = r.photo?.pattern ? clamp(r.photo.bays[0] * 0.08 + 2.27, 2.42, 4.25) : 3.12;
    mat.uniforms.facadeStyle.value.set(
      cadence,
      style === 'classical' || style === 'tracery' ? 4.07 : 3.25,
      ['arcade', 'tracery', 'masonry'].includes(style) ? 1 : 0,
      style === 'timber' ? 1 : 0,
    );
    mat.uniforms.closeDetail.value = 1 - smooth(1350, 2250, s.d);
    const faces = s.d < 2250 ? current.total : current.coarse;
    current.geo.setDrawRange(0, 3 * faces);
    info.editionTriangles = faces;
    const key = [scale.toFixed(4), info.heightRevision, info.fading ? previous : 0].join('/');
    if (current.stamp !== key) {
      for (const g of groups) {
        const h = Math.max(0, fields.sample(g.lon, g.lat, true)) * scale;
        g.base = relative({lon: r.x, lat: r.y}, g.lon, g.lat, h, basePos).y;
      }
      for (let i = 0; i < group.length; i++) base.array[i] = groups[group[i]].base;
      base.needsUpdate = true;
      current.stamp = key;
    }
  }
  return {
    catalog,
    references: atelier.references,
    uniforms,
    height,
    prepare,
    update,
    blocked,
    habitat,
    cover,
    dispose() {
      closed = true;
      cache.forEach(remove);
      cache.clear();
      empty.dispose();
      mat.dispose();
    },
  };
}
