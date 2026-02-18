'use client';
import React, { useEffect, useState } from 'react';
import { apiGet } from '../../../../lib/api';
import { ScorePanel } from '../../../../components/ScorePanel';

export default function PermitPage({ params }: any) {
  const { source, id } = params;
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiGet(`/permit/${source}/${id}`).then(setData).catch(console.error);
  }, [source, id]);

  if (!data) return <div style={{padding:16}}>Loading...</div>;

  return (
    <div style={{maxWidth:1000, margin:'0 auto', padding:16}}>
      <h2>Permit {data.permit_id} ({source})</h2>
      <div style={{fontSize:12, opacity:0.8, marginBottom:12}}>
        Signals are investigative indicators (triage), not proof.
      </div>

      <div style={{border:'1px solid #ddd', padding:12, borderRadius:8}}>
        <div><strong>Status:</strong> {data.status || '-'}</div>
        <div><strong>Type:</strong> {data.permit_type || '-'}</div>
        <div><strong>Issued:</strong> {data.issued_date || '-'}</div>
        {"application_date" in data ? <div><strong>Application:</strong> {data.application_date || '-'}</div> : null}
        <div><strong>Job value:</strong> {data.job_value ?? '-'}</div>
        {"permit_cost" in data ? <div><strong>Permit cost:</strong> {data.permit_cost ?? '-'}</div> : null}
        {"review_days" in data ? <div><strong>Review days:</strong> {data.review_days ?? '-'}</div> : null}

        <div style={{marginTop:10}}>
          <strong>Address:</strong>{" "}
          {data.address ? <a href={`/address/${data.address.address_id}`}>{data.address.std_address}</a> : '-'}
        </div>

        {data.linked_licenses?.length ? (
          <div style={{marginTop:10}}>
            <strong>Linked licenses</strong>
            <ul>
              {data.linked_licenses.map((l:any, idx:number)=>(
                <li key={idx}>
                  {l.license_number} — {l.licensee_name_raw} (match {Math.round((l.match_score||0)*100)}%)
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <div style={{marginTop:10, fontSize:12, opacity:0.8}}>
            No linked licenses yet. (Run matching pipeline or load contractor_permit_links.)
          </div>
        )}
      </div>
    </div>
  );
}
