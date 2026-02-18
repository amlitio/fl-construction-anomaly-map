'use client';
import React, { useEffect, useState } from 'react';
import { apiGet } from '../lib/api';
import { SearchResult, GeoJSON } from '../lib/types';
import { MapView } from '../components/MapView';
import { Filters } from '../components/Filters';

const DEFAULT_BBOX = process.env.MAP_DEFAULT_BBOX || "-80.40,25.50,-80.05,25.90";

export default function HomePage() {
  const [source, setSource] = useState<'mdc'|'miami'>('mdc');
  const [bbox, setBbox] = useState<string>(DEFAULT_BBOX);
  const [q, setQ] = useState<string>('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [geojson, setGeojson] = useState<GeoJSON>({type:'FeatureCollection', features:[]});
  const [selected, setSelected] = useState<any>(null);

  async function loadPermits() {
    const data = await apiGet<GeoJSON>(`/map/permits?source=${source}&bbox=${encodeURIComponent(bbox)}&limit=500`);
    setGeojson(data);
  }

  useEffect(() => {
    loadPermits().catch(console.error);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source, bbox]);

  async function doSearch() {
    if (q.trim().length < 2) { setResults([]); return; }
    const data = await apiGet<SearchResult[]>(`/search?q=${encodeURIComponent(q.trim())}`);
    setResults(data);
  }

  function openResult(r: SearchResult) {
    if (r.type === 'permit') {
      const [src, pid] = r.id.split(':');
      window.location.href = `/permit/${src}/${pid}`;
    } else if (r.type === 'license') {
      // r.id is internal uuid; license page is by license_number in this MVP, so just search again.
      alert('Open licenses from permit links or by license number endpoint. For now use API /license/{license_number}.');
    } else if (r.type === 'entity') {
      alert('Entity page is by Sunbiz document number endpoint. Use /entity/{sunbiz_doc_number}.');
    } else if (r.type === 'address') {
      window.location.href = `/address/${r.id}`;
    }
  }

  return (
    <div style={{maxWidth:1200, margin:'0 auto', padding:16}}>
      <h2 style={{marginBottom:6}}>Florida Construction Anomaly Map (MVP)</h2>
      <div style={{fontSize:12, opacity:0.8, marginBottom:12}}>
        Signals are investigative indicators (triage), not proof. Click through to supporting records.
      </div>

      <div style={{display:'flex', gap:12, alignItems:'center', marginBottom:12, flexWrap:'wrap'}}>
        <Filters source={source} setSource={setSource} bbox={bbox} setBbox={setBbox} />
        <div style={{display:'flex', gap:8, alignItems:'center'}}>
          <input value={q} onChange={(e)=>setQ(e.target.value)} placeholder="Search contractor / entity / permit / address" style={{width:360}} />
          <button onClick={doSearch}>Search</button>
        </div>
      </div>

      {results.length > 0 && (
        <div style={{border:'1px solid #ddd', padding:8, borderRadius:8, marginBottom:12}}>
          <div style={{fontWeight:600, marginBottom:6}}>Search results</div>
          <ul style={{margin:0, paddingLeft:18}}>
            {results.slice(0,10).map((r, idx)=>(
              <li key={idx} style={{marginBottom:4}}>
                <a href="#" onClick={(e)=>{e.preventDefault(); openResult(r);}}>
                  {r.label}
                </a>
                {r.subtitle ? <span style={{fontSize:12, opacity:0.75}}> — {r.subtitle}</span> : null}
              </li>
            ))}
          </ul>
        </div>
      )}

      <MapView geojson={geojson} onClickFeature={(p)=>setSelected(p)} />

      {selected && (
        <div style={{marginTop:12, border:'1px solid #ddd', padding:12, borderRadius:8}}>
          <div style={{fontWeight:700}}>Selected permit</div>
          <div style={{fontSize:12, marginTop:6}}>
            <div><strong>ID:</strong> {selected.permit_id} ({selected.source})</div>
            <div><strong>Type:</strong> {selected.permit_type || '-'}</div>
            <div><strong>Status:</strong> {selected.status || '-'}</div>
            <div><strong>Issued:</strong> {selected.issued_date || '-'}</div>
            <div><strong>Value:</strong> {selected.job_value ?? '-'}</div>
            <div><strong>Address:</strong> {selected.std_address || '-'}</div>
          </div>
          <div style={{marginTop:8}}>
            <a href={`/permit/${selected.source}/${selected.permit_id}`}>Open details</a>
            {selected.address_id ? <span> | <a href={`/address/${selected.address_id}`}>Open address</a></span> : null}
          </div>
        </div>
      )}
    </div>
  );
}


// Ops console link (hidden-ish)

/* eslint-disable */
