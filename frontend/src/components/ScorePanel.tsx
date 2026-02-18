'use client';
import React from 'react';

export function ScorePanel({ score }: { score: any }) {
  if (!score) return null;
  return (
    <div style={{border:'1px solid #ddd', padding:12, borderRadius:8}}>
      <div style={{fontWeight:700, marginBottom:6}}>Risk / Anomaly Score: {score.score_total}/100</div>
      <div style={{fontSize:12, opacity:0.8, marginBottom:8}}>
        Signals are investigative indicators (triage), not proof.
      </div>
      <div style={{display:'grid', gridTemplateColumns:'1fr 1fr', gap:8, fontSize:12}}>
        {Object.entries(score.components || {}).map(([k,v]: any) => (
          <div key={k}><strong>{k}</strong>: {v}</div>
        ))}
      </div>
      <div style={{marginTop:10}}>
        <div style={{fontWeight:600, marginBottom:6}}>Why flagged</div>
        <ul style={{margin:0, paddingLeft:18, fontSize:12}}>
          {(score.reasons || []).map((r: any, idx: number) => (
            <li key={idx}><strong>+{r.points}</strong> {r.detail}</li>
          ))}
        </ul>
      </div>
    </div>
  );
}
