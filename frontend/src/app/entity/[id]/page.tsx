'use client';
import React, { useEffect, useState } from 'react';
import { apiGet } from '../../../lib/api';

export default function EntityPage({ params }: any) {
  const id = params.id;
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiGet(`/entity/${id}`).then(setData).catch(console.error);
  }, [id]);

  if (!data) return <div style={{padding:16}}>Loading...</div>;

  return (
    <div style={{maxWidth:1100, margin:'0 auto', padding:16}}>
      <h2>Entity {data.sunbiz_doc_number}</h2>
      <div style={{marginBottom:8}}><strong>{data.entity_name_raw}</strong> — {data.status}</div>

      <div style={{border:'1px solid #ddd', padding:12, borderRadius:8}}>
        <div><strong>Principal:</strong> {data.principal_address || '-'}</div>
        <div><strong>Mailing:</strong> {data.mailing_address || '-'}</div>
        <div><strong>Registered agent:</strong> {data.registered_agent_name_raw || '-'}</div>
        <div><strong>RA address:</strong> {data.registered_agent_address || '-'}</div>
      </div>

      <h3 style={{marginTop:16}}>Officers</h3>
      <ul>
        {data.officers.map((o:any, idx:number)=>(
          <li key={idx}>{o.officer_name_raw} {o.title ? `(${o.title})` : ''}</li>
        ))}
      </ul>

      <h3>Linked licenses</h3>
      <ul>
        {data.linked_licenses.map((l:any, idx:number)=>(
          <li key={idx}>{l.license_number} — {l.licensee_name_raw} (match {Math.round((l.match_score||0)*100)}%)</li>
        ))}
      </ul>

      <h3>Related entities</h3>
      <ul>
        {data.related_entities.map((e:any, idx:number)=>(
          <li key={idx}><a href={`/entity/${e.sunbiz_doc_number}`}>{e.entity_name_raw}</a> — {e.status}</li>
        ))}
      </ul>
    </div>
  );
}
