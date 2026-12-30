import {decode} from './vector-decode.js';
self.onmessage = ({data: {id, bytes, frame}}) => {
  try {
    const r = decode(new Uint8Array(bytes), frame);
    self.postMessage({id, ...r}, [r.pixels.buffer, r.v.buffer, r.ix.buffer, r.bases.buffer]);
  } catch (e) {
    self.postMessage({id, error: String(e)});
  }
};
