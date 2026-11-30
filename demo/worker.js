// Runs the SPARQL engine off the page's main thread, so a slow query never freezes the page.
import init, * as oxigraph from './vendor/oxigraph-0.4.11/web.js';

// Paths are relative to this file: the ontology lives in ../ontology/ in the repository.
const FILES = ['../ontology/idt-ontology.ttl', '../ontology/idt-vocab.ttl', '../ontology/idt-examples.ttl'];
let store = null;

function term(t) {
  if (!t) return null;
  return { t: t.termType, v: t.value, l: t.language || '', d: (t.datatype && t.datatype.value) || '' };
}

async function boot() {
  try {
    await init({ module_or_path: new URL('./vendor/oxigraph-0.4.11/web_bg.wasm', import.meta.url) });
    store = new oxigraph.Store();
  } catch (e) {
    postMessage({ type: 'error', stage: 'engine', message: String(e && e.message ? e.message : e) });
    return;
  }
  try {
    for (const f of FILES) {
      const res = await fetch(new URL('./' + f, self.location.href));
      if (!res.ok) throw new Error(`${f}: HTTP ${res.status}`);
      store.load(await res.text(), { format: 'text/turtle', base_iri: 'https://w3id.org/idt4gdc/' });
    }
    let size = store.size;
    if (typeof size !== 'number') {
      const r = store.query('SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }');
      size = Number(r[0].get('n').value);
    }
    postMessage({ type: 'ready', size, files: FILES.length });
  } catch (e) {
    postMessage({ type: 'error', stage: 'data', message: String(e && e.message ? e.message : e) });
  }
}

onmessage = (ev) => {
  const { id, query } = ev.data;
  if (!store) { postMessage({ type: 'qerror', id, message: 'The engine is not ready yet.' }); return; }
  const t0 = performance.now();
  try {
    const res = store.query(query);
    const ms = performance.now() - t0;
    if (typeof res === 'boolean') { postMessage({ type: 'result', id, kind: 'ask', value: res, ms }); return; }
    const list = Array.isArray(res) ? res : [];
    if (list.length && list[0] && list[0].subject) {
      postMessage({ type: 'result', id, kind: 'quads', ms,
        rows: list.map(q => ({ subject: term(q.subject), predicate: term(q.predicate), object: term(q.object) })) });
      return;
    }
    const keys = new Set();
    const rows = list.map(m => { const o = {}; for (const [k, v] of m) { keys.add(k); o[k] = term(v); } return o; });
    postMessage({ type: 'result', id, kind: 'select', ms, rows, keys: [...keys] });
  } catch (e) {
    postMessage({ type: 'qerror', id, message: String(e && e.message ? e.message : e) });
  }
};

boot();
