/** Same logical asset contract, different transport. SHA-256 checked where available. */
export function makeAssetProvider({manifest,mode,fetcher=globalThis.fetch,loadPack,decode=globalThis.atob,digest=globalThis.crypto?.subtle}) {
  if(manifest?.schemaVersion!==1||!manifest.assets)throw Error('资产清单不兼容');
  const cache=new Map(), packs=new Map();
  async function getPack(name){if(!packs.has(name)){const p=Promise.resolve().then(()=>loadPack(name)).catch(e=>{packs.delete(name);throw e});packs.set(name,p)}return packs.get(name)}
  async function read(id){const item=manifest.assets[id];if(!Object.hasOwn(manifest.assets,id)||!item)throw Error('未知资源: '+id);let buf;
    if(mode==='offline'){
      const pack=await getPack(item.pack);
      if(!Object.hasOwn(pack,id))throw Error('资源包缺失: '+id);
      if (Uint8Array.fromBase64 && decode === globalThis.atob) buf=Uint8Array.fromBase64(pack[id]).buffer;
      else {
        const data=decode(pack[id]), bytes=new Uint8Array(data.length);
        for(let i=0;i<data.length;i++) bytes[i]=data.charCodeAt(i);
        buf=bytes.buffer;
      }
    }
    else {const r=await fetcher('./assets/'+item.file);if(!r.ok)throw Error('资源请求失败: '+id);buf=await r.arrayBuffer()}
    if(buf.byteLength!==item.bytes)throw Error('资源长度错误: '+id);
    if(digest){const actual=Array.from(new Uint8Array(await digest.digest('SHA-256',buf)),x=>x.toString(16).padStart(2,'0')).join('');if(actual!==item.sha256)throw Error('资源校验失败: '+id)}
    return buf;
  }
  return {loadBinary(id){if(!cache.has(id))cache.set(id,read(id).catch(e=>{cache.delete(id);const pack=manifest.assets[id]?.pack;if(pack)packs.delete(pack);throw e}));return cache.get(id).then(b=>b.slice(0))},async loadJSON(id){return JSON.parse(new TextDecoder().decode(await this.loadBinary(id)))},preload(ids){return Promise.all(ids.map(id=>this.loadBinary(id)))},release(id){cache.delete(id);const pack=manifest.assets[id]?.pack;if(pack)packs.delete(pack)},clear(){cache.clear();packs.clear()},integrity:digest?'SHA-256':'length-only'};
}
export function browserPackLoader(name){return new Promise((resolve,reject)=>{const s=document.createElement('script');s.src='./assets/'+name;s.onload=()=>{const pack=globalThis.PlanetPacks?.[name];if(pack){delete globalThis.PlanetPacks[name];resolve(pack)}else reject(Error('未注册资源包: '+name));s.remove()};s.onerror=()=>{s.remove();reject(Error('资源包加载失败: '+name))};document.head.appendChild(s)})}
