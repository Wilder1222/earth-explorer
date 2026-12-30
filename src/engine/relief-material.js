import {color, mix, mx_noise_float, vec3} from 'three/tsl';
import {mineralGrain} from './lookdev.js';
import palette from './relief-palette.json' with {type: 'json'};

export {palette};

// Form is established by the DEM, these layers describe the worked surface.
export function carvedTerrain({point, normal, pigment, rock, green, cliff}) {
  const broad = mx_noise_float(point.mul(vec3(2.9, 3.5, 2.5)));
  const chips = mx_noise_float(point.mul(vec3(49, 57, 47)));
  const flecks = mx_noise_float(point.mul(vec3(156, 117, 132)));
  const bedding = point.x.mul(5.1).add(point.y.mul(10.9)).add(point.z.mul(6.7))
    .add(broad.mul(3.5)).add(chips.mul(.38)).sin().mul(.5).add(.5);
  const seams = bedding.smoothstep(.65, .97);
  const scan = mineralGrain(cliff, point.mul(.84), normal);

  const moss = mix(color(palette.mossShade), color(palette.mossLight),
    broad.mul(.52).add(chips.mul(.23)).add(.36).saturate());
  const planted = mix(pigment, moss, green.mul(.48))
    .mul(chips.mul(.14).add(flecks.mul(.07)).add(.97));
  const granite = mix(color(palette.graniteShade), color(palette.graniteEdge),
    scan.mul(.72).add(bedding.mul(.20)).add(broad.mul(.16)).add(.18).saturate());
  const ledges = mix(granite, color(palette.graniteFace), seams.mul(.31));
  return {
    color: mix(planted, mix(pigment, ledges, .56), rock),
    detail: mix(chips.mul(.027).add(flecks.mul(.014)),
      scan.mul(.098).sub(seams.mul(.035)).add(chips.mul(.031)), rock)
  };
}
