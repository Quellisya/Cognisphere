/* A6: parse the exact immutable bytes supplied by the benchmark, not another asset URL. */
export const WIDTH = 2560, HEIGHT = 1600;
export const CUBE_AXES = ['px', 'nx', 'py', 'ny', 'pz', 'nz'];
export const BABYLON_CUBE_AXES = ['px', 'py', 'pz', 'nx', 'ny', 'nz'];
export const TIERS = [100, 1000, 10000];

export function bytesAt(resources, url) {
  const bytes = resources.get(url);
  if (!(bytes instanceof ArrayBuffer) || !bytes.byteLength) throw Error('冻结资源未读取：' + url);
  return bytes;
}

export function validateGLB(bytes) {
  const d = new DataView(bytes);
  if (d.byteLength < 28 || d.getUint32(0, true) !== 0x46546c67 ||
      d.getUint32(4, true) !== 2 || d.getUint32(8, true) !== d.byteLength ||
      d.getUint32(16, true) !== 0x4e4f534a) throw Error('需完整 glTF 2.0 GLB');
  const n = d.getUint32(12, true);
  if (n % 4 || n + 28 > d.byteLength) throw Error('GLB JSON 块无效');
  const j = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, n)));
  if ((j.buffers || []).some(b => b.uri) ||
      (j.images || []).some(i => i.uri || i.bufferView === undefined))
    throw Error('禁止未进入公共清单的 glTF 外部资源');
  return {
    nodes: j.nodes?.length || 0, meshes: j.meshes?.length || 0, materials: j.materials?.length || 0,
    embeddedImages: j.images?.length || 0, bytes: d.byteLength,
    extensions: j.extensionsUsed || [],
  };
}

/* Local Y-up octahedron, 8 non-shared flat-shaded triangles, same winding as Three's base shape. */
export function octahedronArrays() {
  const points = [[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]];
  const faceIndices = [0,2,4,0,4,3,0,3,5,0,5,2,1,2,5,1,5,3,1,3,4,1,4,2];
  const p = new Float32Array(72), n = new Float32Array(72);
  for (let i = 0; i < faceIndices.length; i += 3) {
    const [a,b,c] = faceIndices.slice(i, i + 3).map(x => points[x]);
    const u = b.map((v,j)=>v-a[j]), v = c.map((x,j)=>x-a[j]);
    const w = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]];
    const ln = Math.hypot(...w);
    for (let k = 0; k < 3; ++k) {
      p.set([a,b,c][k], 3*(i+k)); n.set(w.map(x=>x/ln), 3*(i+k));
    }
  }
  return {positions:p, normals:n, indices:new Uint16Array(Array.from({length:24},(_,i)=>i))};
}

/* Babylon's thin-instance storage uses four columns with translation in indices 12–14. */
export function probeMatrices(bytes, probe) {
  if (probe.count !== 10000 || probe.strideFloats !== 4 || bytes.byteLength !== probe.count * 16 ||
      !TIERS.every((v,i)=>Object.is(probe.counts?.[i],v))) throw Error('探针二进制布局或负载档不一致');
  const d = new DataView(bytes), out = new Float32Array(probe.count * 16);
  for (let i = 0; i < probe.count; i++) {
    const src = i * 16, target = i * 16;
    const x = d.getFloat32(src,true), y = d.getFloat32(src+4,true), z = d.getFloat32(src+8,true), r = d.getFloat32(src+12,true);
    if (![x,y,z,r].every(Number.isFinite) || r <= 0) throw Error('探针坐标或尺度无效');
    out[target] = out[target+5] = out[target+10] = r;
    out[target+12] = x; out[target+13] = y; out[target+14] = z; out[target+15] = 1;
  }
  return out;
}

export function qualityRows(fixture) {
  const rows = fixture.quality?.levels, all = fixture.lights.points.length;
  if (rows?.length !== 4) throw Error('需要固定的四个公共质量档');
  for (let i=0;i<rows.length;i++) {
    const q = rows[i], p = rows[i-1];
    if (q.level !== i || q.farSetCount !== 4 || q.reflectionSize !== 128 ||
        !Number.isInteger(q.pointLightCount) || q.pointLightCount < 1 || q.pointLightCount > all ||
        !Number.isInteger(q.rainCount) || q.rainCount > fixture.weather.rain.maxCount || q.rainCount < 1 ||
        ![1024,2048].includes(q.shadowMapSize) ||
        (p && (q.pointLightCount > p.pointLightCount || q.rainCount > p.rainCount || q.shadowMapSize > p.shadowMapSize)))
      throw Error('拒绝非公平对照质量档 L'+i);
  }
  return rows;
}
