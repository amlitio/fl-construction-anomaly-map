'use client';
import React, { useEffect, useState } from 'react';
import { apiGet } from '../../../lib/api';
import { ScorePanel } from '../../../components/ScorePanel';

export default function AddressPage({ params }: any) {
  const id = params.id;
  const [data, setData] = useState<any>(null);
  const [score, setScore] = useState<any>(null);

  useEffect(() => {
    apiGet(`/address/${id}`).then(setData).catch(console.error);
    apiGet(`/score/address/${id}`).then(setScore).catch(()=>{});
  }, [id]);

  if (!data) return <div style={{padding:16}}>Loading...</div>;

  return (
    <div style={{maxWidth:1100, margin:'0 auto', padding:16}}>
      <h2>Address</h2>
      <div style={{marginBottom:12}}>{data.std_address} {data.city ? `, ${data.city}` : ''} {data.state || ''} {data.zip || ''}</div>

      <ScorePanel score={score} />

      <h3 style={{marginTop:16}}>Entities</h3>
      <ul>
        {data.entities.map((e:any, idx:number)=>(
          <li key={idx}><a href={`/entity/${e.sunbiz_doc_number}`}>{e.entity_name_raw}</a> — {e.status}</li>
        ))}
      </ul>

      <h3>Licenses</h3>
      <ul>
        {data.licenses.map((l:any, idx:number)=>(
          <li key={idx}>{l.license_number} — {l.licensee_name_raw} — {l.status}</li>
        ))}
      </ul>

      <h3>Permits</h3>
      <div style={{display:'grid', gridTemplateColumns:'1fr 1fr', gap:12}}>
        <div>
          <h4>Miami-Dade</h4>
          <ul>
            {data.permits.mdc.map((p:any, idx:number)=>(
              <li key={idx}><a href={`/permit/mdc/${p.permit_id}`}>{p.permit_id}</a> — {p.permit_type || ''}</li>
            ))}
          </ul>
        </div>
        <div>
          <h4>City of Miami</h4>
          <ul>
            {data.permits.miami.map((p:any, idx:number)=>(
              <li key={idx}><a href={`/permit/miami/${p.permit_id}`}>{p.permit_id}</a> — {p.permit_type || ''}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
