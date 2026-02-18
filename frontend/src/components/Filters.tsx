'use client';
import React from 'react';

export function Filters(props: any) {
  const { source, setSource, bbox, setBbox } = props;
  return (
    <div style={{display:'flex', gap:8, alignItems:'center', flexWrap:'wrap'}}>
      <label style={{fontSize:12}}>
        Source:&nbsp;
        <select value={source} onChange={(e)=>setSource(e.target.value)}>
          <option value="mdc">Miami-Dade</option>
          <option value="miami">City of Miami</option>
        </select>
      </label>
      <label style={{fontSize:12}}>
        BBox:&nbsp;
        <input value={bbox} onChange={(e)=>setBbox(e.target.value)} style={{width:260}} />
      </label>
    </div>
  );
}
