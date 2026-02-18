'use client';

import { useEffect, useState } from 'react';
import OpsLayout from '../../../../components/OpsLayout';
import { opsGet, opsPostQuery } from '../../../../lib/opsApi';

type Row = any;

export default function ReviewPermitLicense() {
  const [rows, setRows] = useState<Row[]>([]);
  const [err, setErr] = useState<string>('');
  const [busyId, setBusyId] = useState<string>('');

  async function load() {
    setErr('');
    try {
      const data = await opsGet('/ops/review/permit-license?limit=100&status=pending');
      setRows(data);
    } catch (e:any) {
      setErr(e.message || String(e));
    }
  }

  useEffect(() => { load(); }, []);

  async function act(link_id: string, action: 'approved'|'rejected') {
    setBusyId(link_id);
    setErr('');
    try {
      await opsPostQuery(`/ops/review/permit-license/${link_id}`, { action });
      await load();
    } catch (e:any) {
      setErr(e.message || String(e));
    } finally {
      setBusyId('');
    }
  }

  return (
    <OpsLayout>
      <h2 style={{ margin: 0 }}>Review queue: Permit ↔ License</h2>
      <p style={{ color: '#6b7280' }}>Borderline permit-to-license links (status=pending). Approve or reject to lock status.</p>

      {err && (
        <div style={{ padding: 12, border: '1px solid #fecaca', background: '#fff1f2', color: '#991b1b', borderRadius: 10, marginBottom: 16 }}>
          <b>Error:</b> {err}
        </div>
      )}

      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '1px solid #e5e7eb' }}>
              <th style={{ padding: 8 }}>Score</th>
              <th style={{ padding: 8 }}>Permit</th>
              <th style={{ padding: 8 }}>License</th>
              <th style={{ padding: 8 }}>Method</th>
              <th style={{ padding: 8 }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(r => (
              <tr key={r.link_id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                <td style={{ padding: 8, fontFamily: 'ui-monospace' }}>{Number(r.match_score).toFixed(3)}</td>
                <td style={{ padding: 8 }}>
                  <div><b>{r.source}:{r.permit_id}</b></div>
                </td>
                <td style={{ padding: 8 }}>
                  <div><b>{r.license_number}</b></div>
                  <div style={{ color: '#6b7280' }}>{r.licensee_name_raw}</div>
                </td>
                <td style={{ padding: 8 }}>{r.match_method}</td>
                <td style={{ padding: 8, whiteSpace: 'nowrap' }}>
                  <button disabled={busyId===r.link_id} onClick={() => act(r.link_id, 'approved')}
                    style={{ padding: '6px 10px', border: '1px solid #e5e7eb', borderRadius: 8, marginRight: 8 }}>
                    Approve
                  </button>
                  <button disabled={busyId===r.link_id} onClick={() => act(r.link_id, 'rejected')}
                    style={{ padding: '6px 10px', border: '1px solid #e5e7eb', borderRadius: 8 }}>
                    Reject
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </OpsLayout>
  );
}
