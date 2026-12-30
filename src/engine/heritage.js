import {monuments, greatWall} from './world-sites.js';
import {separation} from './navigation.js';
import {markerLayer, placePin} from './map-markers.js';

const types = {C: '文化遗产', N: '自然遗产', M: '混合遗产'};
const carved = {
  483: 'kukulkan',
  404: 'parthenon',
  166: 'sydney',
  881: 'heaven',
  252: 'taj',
  426: 'bigben',
  86: 'giza',
};
const aliases = {
  75: '科罗拉多大峡谷 Grand Canyon',
  120: '珠穆朗玛峰 Everest',
  308: '优胜美地 约塞米蒂',
  357: '卡帕多奇亚 格雷梅',
  438: '万里长城 八达岭 山海关 嘉峪关',
  439: '故宫 紫禁城 沈阳故宫 北京故宫',
  640: '张家界',
  668: '吴哥 吴哥窟 Angkor Wat',
  637: '九寨',
  274: '马丘比丘',
  483: '羽蛇神',
  404: '帕特农',
  1418: '富士山',
};
const translated = {
  438: ['八达岭', '山海关', '嘉峪关'],
  439: ['北京故宫', '沈阳故宫'],
  868: ['图卢兹圣塞尔南大教堂'],
  1567: ['泰恩科特公墓'],
};
// Focus the camera on a recognisable part of extensive properties. The component
// selector always exposes the original coordinates, independently of these views.
const views = {
  1: [-90.5013, -0.68986, 123000, 20, 43],
  28: [-110.49, 44.722, 14800, -34, 54],
  75: [-112.0906, 36.101, 13500, 28, 59],
  120: [86.92521, 27.98883, 8800, 18, 70],
  154: [145.82, -16.53, 48000, -18, 36],
  156: [34.81, -2.691, 15600, 18, 46],
  447: [131.036, -25.345, 6300, 27, 64],
  357: [34.846, 38.642, 2900, 23, 60],
  274: [-72.545, -13.163, 2670, -26, 61],
  308: [-119.564, 37.745, 10500, 74, 59],
  547: [118.168, 30.136, 8300, 17, 60],
  637: [103.89, 33.159, 8900, 165, 57],
  640: [110.44, 29.35, 7000, -48, 56],
  668: [103.867, 13.4125, 2220, -87, 53],
  1418: [138.727, 35.3606, 10100, 8, 71],
  509: [25.85539, -17.92453, 3210, -26, 59],
  754: [107.57, 53.17, 146000, 39, 47],
};
const highlights = [
  75, 483, 547, 637, 404, 274, 28, 154, 438, 668, 640, 1, 881, 308, 447, 166, 86, 252, 509, 1418, 403, 156,
  672, 715, 754, 120, 439, 426, 998,
];
const normalise = (s) =>
  s
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/['’·\s-]/g, '');
export function heritageIndex(records) {
  const display = new Intl.DisplayNames('zh-CN', {type: 'region'});
  const list = records
    .map(([id, name, en, cat, year, iso, ha, parts, rep]) => {
      if (id === 357) name = '格雷梅国家公园与卡帕多奇亚岩石遗址';
      const region = iso.map((c) => display.of(c)).join('、') || '耶路撒冷';
      const model = id === 438 ? greatWall : monuments.find((p) => p.id === carved[id] || p.uidKey === id);
      const place = {
        uid: id,
        id: 'wh-' + id,
        cat,
        year,
        name,
        en,
        region,
        parts,
        rep,
        ha,
        model,
        priority: -2,
        kind: types[cat],
        href: 'https://whc.unesco.org/en/list/' + id + '/',
        source: 'UNESCO · ' + year,
        key: aliases[id] || '',
      };
      const range = cat === 'C' ? [570, 5300] : [4800, 36000];
      const altitude = ha
        ? Math.max(range[0], Math.min(range[1], Math.sqrt(ha / parts.length) * 156))
        : cat === 'C'
          ? 1640
          : 9900;
      const [lon, lat, d, yaw, tilt] = views[id] || [
        parts[0][1],
        parts[0][2],
        altitude,
        -28,
        cat === 'C' ? 52 : 56,
      ];
      const priority = highlights.indexOf(id);
      return {
        ...place,
        lon: model?.lon ?? lon,
        lat: model?.lat ?? lat,
        pose: model?.pose || [d, yaw, tilt, 0],
        part: -1,
        rank: priority < 0 ? 50 : priority,
        label: translated[id] || [],
        search: normalise(
          [name, en, region, year, id, place.key, ...iso, ...parts.map((p) => p[0])].join(' '),
        ),
        detail:
          region +
          ' · ' +
          year +
          ' 年列入' +
          (rep ? ' · 代表点' : model ? ' · 专属模型' : ' · 地形与地图') +
          (model
            ? '。' + model.detail
            : rep
              ? ' · ' + translated[id][0]
              : parts.length > 1
                ? ' · ' + parts.length + ' 个组成地点'
                : ''),
      };
    })
    .sort((a, b) => a.rank - b.rank || b.year - a.year || a.uid - b.uid);
  return list;
}
export function partView(parent, index) {
  const cell = parent.parts[index];
  if (!cell) return parent;
  const [name, lon, lat] = cell;
  return {
    ...parent,
    lon,
    lat,
    part: index,
    en: name || parent.en,
    detail: parent.region + ' · ' + parent.year + ' 年列入 · ' + (parent.label[index] || name || '名录坐标'),
    pose: [parent.cat === 'C' ? 1180 : 7500, -20, 52, 0],
  };
}

export function heritageUI(data, renderer, visit, redraw, eye, otherModels) {
  const el = (id) => document.getElementById(id);
  const list = heritageIndex(data.rows);
  const models = [greatWall, ...monuments, ...otherModels];
  const labels = {
    scan: '测绘屋面',
    carved: '专属造型',
    outline: '轮廓推绘',
    terrain: '地貌写生',
    coast: '海岸与礁带',
  };
  for (const p of list) {
    const r = renderer.catalog.get(p.uid);
    if (!r) continue;
    const tag = p.model
      ? '专属造型'
      : r.structures
        ? '建筑群'
        : r.reef
          ? '礁带浮雕'
          : r.rocks
            ? '山岩浮雕'
            : '地形浮雕';
    p.edition = r;
    p.tag = labels[r.subject?.type] || tag;
    if (['scan', 'carved'].includes(r.subject?.type)) {
      const [x, z, d, a, b, t] = r.subject.focus;
      p.pose = [Math.max(d * 1.54, Math.hypot(x, z) * 3.2 + d), b - 17, t - 10, a * 0.9];
    }
    if (!p.model) {
      const caption = r.structures
        ? '地图轮廓生成 ' + r.structures + ' 个建筑分部，未记录的高度、屋顶和窗格按风格推算。'
        : r.reef
          ? '礁带按 Natural Earth 概化礁线着色，浅滩宽度与珊瑚色块为示意。'
          : r.rocks
            ? '依据高程数据塑造山脊与谷地，岩块按坡度分布。'
            : '高程数据生成的局部浮雕，未含独立建筑。';
      p.detail =
        p.detail.replace(' · 地形与地图', '') +
        '。' +
        (r.subject?.type === 'scan'
          ? '屋脊与墙面按当地测绘高程塑形，门窗和配色经过手绘处理。'
          : r.subject?.type === 'carved'
            ? '按主体的结构特征单独造型，装饰细节经过艺术化处理。'
            : caption);
    }
    p.search +=
      ' ' +
      normalise(
        [
          p.model?.name || '',
          p.model?.en || '',
          tag,
          p.tag,
          r.subject?.mappedName || '',
          r.subject?.depth ? 'AI估深' : '',
          r.photo ? '实景参考' : '',
          r.studio.facades ? '立面细节' : '',
        ].join(' '),
      );
  }
  const controls = el('heritage-types'),
    results = el('heritage-items'),
    query = el('heritage-query');
  let subset = list,
    page = 0,
    category = '',
    sortNear = false;
  const cap = 16;
  function render() {
    el('heritage-status').textContent = subset.length
      ? '共 ' + subset.length + ' 项　' + (page + 1) + ' / ' + Math.ceil(subset.length / cap)
      : '没有匹配地点';
    el('heritage-back').disabled = !page;
    el('heritage-more').disabled = (page + 1) * cap >= subset.length;
    results.replaceChildren(
      ...subset.slice(page * cap, (page + 1) * cap).map((p) => {
        const b = document.createElement('button'),
          caption = document.createElement('small'),
          title = document.createElement('b');
        b.dataset.record = p.id;
        b.dataset.type = p.cat || 'D';
        title.textContent = p.name;
        const region = p.region?.split('、')[0];
        caption.textContent = p.uid
          ? [
              region + (p.region.includes('、') ? '等' : ''),
              p.kind,
              p.year +
                ' · ' +
                p.tag +
                (p.rep ? ' · 代表点' : p.parts.length > 1 ? ' · ' + p.parts.length + ' 处' : ''),
            ].join(' · ')
          : p.kind + ' · 专属模型';
        if (sortNear)
          caption.textContent += '　' + Math.round(separation(eye, p) / 1000).toLocaleString() + ' km';
        b.append(title, caption);
        b.onclick = () => visit(p);
        return b;
      }),
    );
    results.scrollTop = 0;
  }
  function filter() {
    const q = normalise(query.value.trim());
    subset = (category === 'D' ? models : list).filter(
      (p) =>
        (category === 'D' ||
          !category ||
          p.cat === category ||
          (category === 'S' && ['scan', 'carved'].includes(p.edition?.subject?.type))) &&
        (!q || (p.search || normalise(p.name + p.kind + p.en + p.key)).includes(q)),
    );
    if (category === 'S')
      subset.sort(
        (a, b) => Number(b.edition.subject.type === 'carved') - Number(a.edition.subject.type === 'carved'),
      );
    if (sortNear) subset.sort((a, b) => separation(eye, a) - separation(eye, b));
    if (/^\d+$/.test(q)) subset.sort((a, b) => Number(b.uid === Number(q)) - Number(a.uid === Number(q)));
    page = 0;
    render();
    redraw();
  }
  for (const [code, name] of [
    ['', '全部'],
    ['N', '自然'],
    ['C', '文化'],
    ['M', '混合'],
    ['S', '新作'],
    ['D', '专属地标'],
  ]) {
    const b = document.createElement('button');
    b.textContent = name;
    if (code === 'S') b.title = '测绘屋面与新增独立造型';
    b.dataset.type = code;
    b.setAttribute('aria-pressed', String(code === category));
    b.onclick = () => {
      category = code;
      for (const n of controls.children) n.setAttribute('aria-pressed', String(n === b));
      filter();
    };
    controls.append(b);
  }
  query.oninput = filter;
  query.onkeydown = (e) => {
    if (e.key === 'Enter' && !e.isComposing) results.firstChild?.click();
  };
  el('heritage-back').onclick = () => {
    page--;
    render();
  };
  el('heritage-more').onclick = () => {
    page++;
    render();
  };
  el('heritage-near').onclick = () => {
    sortNear = !sortNear;
    el('heritage-near').setAttribute('aria-pressed', String(sortNear));
    el('heritage-near').textContent = sortNear ? '恢复精选' : '离我最近';
    filter();
  };
  el('heritage-open').addEventListener('click', () => {
    if (sortNear) filter();
  });
  render();
  const chooser = el('components'),
    closer = el('inspect-place');
  function closeView(p) {
    const r = p.edition;
    const [x, z, range, lift, bearing, pitch] = r.subject?.focus ||
      r.detail ||
      r.focus || [0, 0, Math.max(240, Math.min(1750, r.half * 0.53)), 0];
    const [d, yaw, tilt, h] = p.pose;
    const pose = p.model
      ? [Math.max(46, d * 0.69), yaw + (p.uid === 439 ? -8 : 21), Math.min(76, tilt + 2), h]
      : [Math.min(d * 0.72, range), bearing ?? yaw + 18, pitch ?? (r.detail ? 58 : 53), lift];
    return {
      ...p,
      nearView: true,
      lon: p.lon + (p.model ? 0 : x / 111195 / Math.cos((p.lat * Math.PI) / 180)),
      lat: p.lat - (p.model ? 0 : z / 111195),
      pose,
    };
  }
  const study = el('study'),
    readNotes = el('study-open');
  study.onkeydown = (e) => e.stopPropagation();
  study.onclick = (e) => {
    const b = study.getBoundingClientRect();
    if (
      e.target === study &&
      (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom)
    )
      study.close();
  };
  function openNotes(p, model, record) {
    const data = record?.studio;
    const photo = record?.photo || renderer.references[model?.id];
    const subject = record?.subject;
    const heading = model ? '独立地标' : labels[subject?.type] || (data.facades ? '建筑群' : '地貌浮雕');
    el('study-kind').textContent = '微缩地球　/　' + heading + (record ? '　№ ' + record.id : '');
    el('study-title').textContent = model?.name || p.name;
    const description = [];
    if (model) description.push(model.detail, '主体按特征造型，比例和装饰有艺术化处理。');
    if (subject?.survey)
      description.push(
        (subject.survey.crs === 2154 ? '法国 IGN' : '荷兰 AHN') +
          ' · 地面采样间距 ' +
          subject.survey.pitch +
          ' 米。',
      );
    if (subject?.type === 'scan')
      description.push('局部屋面取自地表和裸地高程之差。立面、门窗与檐下阴影为推绘，树冠也可能混入屋面。');
    else if (subject?.type === 'carved')
      description.push('根据代表建筑的结构逐层造型。位置和装饰作了概化，不能用于测量。');
    else if (subject?.type === 'outline')
      description.push(
        '选取附近' +
          (subject.mappedName ? '的「' + subject.mappedName + '」' : '一栋建筑') +
          '，按其平面推绘檐线、门窗。主体识别待核实。',
      );
    if (data?.facades && !subject?.mask)
      description.push(
        '地图记录了 ' +
          record.structures +
          ' 个建筑分部，其中 ' +
          record.elevated +
          ' 个有高度或层数。为其中 ' +
          data.facades +
          (data.openings
            ? ' 个分部推算了檐线和 ' + data.openings.toLocaleString('zh-CN') + ' 处门窗开口。'
            : ' 个分部补绘了墙顶压石和砌体层次。'),
      );
    else if (!subject?.mask && !model && !record?.structures)
      description.push('依照当地高程绘制起伏。此处没有独立建筑造型。');
    el('study-geometry').textContent = description.filter(Boolean).join('');
    const coverNames = {
      10: '林地',
      20: '灌丛',
      30: '草地',
      40: '耕地',
      50: '建成区',
      60: '裸地',
      70: '冰雪',
      80: '水体',
      90: '湿地',
      95: '红树林',
      100: '苔藓地',
    };
    el('study-cover').textContent = data?.cover.length
      ? 'ESA WorldCover 2021 记录了' +
        data.cover
          .map((k) => coverNames[k])
          .filter(Boolean)
          .join('、') +
        '。树木、岩石与水纹的位置经过概化。'
      : '';
    el('study-photo').textContent = photo
      ? (data?.openings && photo.pattern
          ? '参考照片中的色彩与重复轮廓，调整局部配色和窗列间距。'
          : '参考实景照片提取配色。') + '单张照片无法确定背面结构或精确尺寸。'
      : '此处没有可用的参考照片，采用分区色板。';
    if (subject?.depth) el('study-photo').textContent += ' AI 估算了照片中的相对远近，未标定实际尺寸。';
    const swatches = el('study-colors');
    swatches.replaceChildren();
    for (const [id, name] of [
      ['wall', '浅色表面'],
      ['roof', '暖色表面'],
      ['leaf', '植被'],
      ['stone', '背景中间色'],
    ]) {
      if (!photo?.[id]) continue;
      const chip = document.createElement('span');
      chip.title = name;
      chip.style.backgroundColor = 'rgb(' + photo[id].join(',') + ')';
      swatches.append(chip);
    }
    const ref = el('study-credit');
    ref.hidden = !photo?.url.startsWith('https://commons.wikimedia.org/wiki/File:');
    if (!ref.hidden) {
      ref.href = photo.url;
      ref.textContent = '查看参考照片 ↗';
      ref.title = photo.title;
    }
    el('study-author').textContent = photo
      ? [photo.author, photo.license, 'Wikimedia Commons'].filter(Boolean).join(' · ')
      : '';
    study.showModal();
  }
  function current(p) {
    const parent = p?.uid && list.find((t) => t.uid === p.uid);
    const model = parent?.model || (p && models.find((m) => m.id === p.id));
    const record = parent?.edition || renderer.catalog.get(model?.uidKey);
    readNotes.hidden = (!record && !model) || p?.part >= 0;
    readNotes.onclick = () => openNotes(p, model, record);
    closer.hidden = !parent?.edition || p.part >= 0;
    if (!closer.hidden) {
      closer.textContent = p.nearView
        ? '返回全景'
        : parent.model || parent.edition.subject?.type === 'carved'
          ? '近看地标'
          : parent.edition.detail || ['scan', 'outline'].includes(parent.edition.subject?.type)
            ? '近看建筑'
            : '近看地貌';
      closer.onclick = () => visit(p.nearView ? parent : closeView(parent));
    }
    if (!parent && model?.carved) {
      closer.hidden = false;
      closer.textContent = p.nearView ? '返回全景' : '近看地标';
      const [d, yaw, tilt, h] = model.pose;
      closer.onclick = () =>
        visit(
          p.nearView
            ? model
            : {...model, nearView: true, pose: [Math.max(40, d * 0.62), yaw + 13, Math.min(76, tilt + 4), h]},
        );
    }
    chooser.hidden = !p?.uid || p.rep || (!p.model && !views[p.uid] && p.parts.length === 1);
    if (chooser.hidden) return;

    chooser.replaceChildren(
      new Option(
        parent.model
          ? '专属模型 · ' + parent.model.name
          : views[p.uid]
            ? '推荐视角'
            : '组成地点 · ' + p.parts.length + ' 处',
        -1,
      ),
      ...p.parts.map(
        ([name], i) =>
          new Option(p.parts.length === 1 ? '名录坐标' : i + 1 + ' · ' + (p.label[i] || name), i),
      ),
    );
    chooser.value = String(p.part);
    chooser.onchange = () => visit(partView(parent, Number(chooser.value)));
  }
  const pins = markerLayer(el('pins'), () => {
    const b = document.createElement('button');
    b.className = 'pin heritage-pin';
    b.append(document.createElement('span'));
    b.onclick = () => visit(b.destination);
    return b;
  });
  function drawPins(site, boxes) {
    let used = 0;
    const mobile = innerWidth < 880;
    const limit = mobile ? 4 : 9;
    const selected = !!site.uid;
    const catalog = el('heritage').hidden || el('drawer').hidden ? list : subset;
    const points = selected ? [site, ...catalog] : catalog;
    const cutoff = Math.min(104, eye.d / 87000);
    const coslat = Math.max(0.08, Math.cos((eye.lat * Math.PI) / 180));
    for (const p of points) {
      if (used >= limit) break;
      if (selected && p !== site && p.uid === site.uid) continue;
      if (
        Math.abs(p.lat - eye.lat) > cutoff ||
        Math.abs(((p.lon - eye.lon + 540) % 360) - 180) * coslat > cutoff * 1.45
      )
        continue;
      const point = renderer.project(p);
      if (!point || point.facing < 0.29) continue;
      const {x, y} = point;
      if (
        x < (mobile ? 27 : innerWidth * 0.3) ||
        x > innerWidth - 88 ||
        y < 115 ||
        y > innerHeight * (mobile ? 0.59 : 0.84)
      )
        continue;
      if (boxes.some((q) => Math.abs(q.x - x) < (mobile ? 74 : 168) && Math.abs(q.y - y) < 54)) continue;
      const b = pins.show(p.id);
      used++;
      if (b.destination !== p) {
        b.destination = p;
        b.title = p.name;
        b.setAttribute('aria-label', '飞往' + p.name);
        b.firstChild.textContent = p.name.length > 9 ? p.name.slice(0, 8) + '…' : p.name;
        b.dataset.type = p.cat || 'D';
      }
      placePin(b, point);
      boxes.push(point);
    }
    pins.finish();
  }
  return {
    list,
    closeView,
    current,
    drawPins,
    step(p, k) {
      const chain = subset.length > 1 && subset.some((t) => t.uid === p.uid) ? subset : list;
      visit(chain[(chain.findIndex((t) => t.uid === p.uid) + k + chain.length) % chain.length]);
    },
  };
}
