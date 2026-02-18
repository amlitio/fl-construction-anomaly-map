'use client';

import { useEffect, useState } from 'react';
import OpsLayout from '../../components/OpsLayout';
import { opsGet, opsPost, setApiKey, getApiKey } from '../../lib/opsApi';

type JobRun = {
  job_run_id: string;
  job_type: string;
  task_id: string | null;
  requested_by: string | null;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
};

export default function OpsDashboard() {
  const [apiKey, setKey] = useState<string>(getApiKey() || '');
  const [jobs, setJobs] = useState<JobRun[]>([]);
  const [err, setErr] = useState<string>('');
  const [busy, setBusy] = useState<string>('');

  async function refresh() {
    setErr('');
    try {
      const data = await opsGet('/ops/jobs/recent?limit=50');
      setJobs(data);
    } catch (e: any) {
      setErr(e.message || String(e));
    }
  }

  useEffect(() => { refresh(); }, []);

  async function run(path: string, label: string) {
    setBusy(label);
    setErr('');
    try {
      await opsPost(path);
      await refresh();
    } catch (e: any) {
      setErr(e.message || String(e));
    } finally {
      setBusy('');
    }
  }

  return (
    <OpsLayout>
      <h2 style={{ margin: 0 }}>Dashboard</h2>
      <p style={{ color: '#6b7280' }}>
        Trigger data refresh, run linking, and monitor job outcomes. Your API key is stored locally in this browser.
      </p>

      <div style={{ display: 'flex', gap: 8, alignItems: 'center', marginBottom: 16 }}>
        <label style={{ fontSize: 12, color: '#374151' }}>X-API-Key</label>
        <input
          value={apiKey}
          onChange={(e) => setKey(e.target.value)}
          placeholder="paste ADMIN_API_KEY here"
          style={{ width: 420, padding: 8, border: '1px solid #e5e7eb', borderRadius: 8 }}
        />
        <button
          onClick={() => { setApiKey(apiKey); refresh(); }}
          style={{ padding: '8px 12px', border: '1px solid #e5e7eb', borderRadius: 8 }}
        >
          Save
        </button>
        <button
          onClick={() => refresh()}
          style={{ padding: '8px 12px', border: '1px solid #e5e7eb', borderRadius: 8 }}
        >
          Refresh
        </button>
      </div>

      <div style={{ display: 'flex', gap: 10, marginBottom: 18, flexWrap: 'wrap' }}>
        <button disabled={!!busy} onClick={() => run('/ops/jobs/mdc/refresh', 'MDC Refresh')}
          style={{ padding: '10px 14px', border: '1px solid #e5e7eb', borderRadius: 10 }}>
          {busy === 'MDC Refresh' ? 'Running…' : 'Refresh Miami-Dade Permits'}
        </button>
        <button disabled={!!busy} onClick={() => run('/ops/jobs/miami/refresh', 'Miami Refresh')}
          style={{ padding: '10px 14px', border: '1px solid #e5e7eb', borderRadius: 10 }}>
          {busy === 'Miami Refresh' ? 'Running…' : 'Refresh City of Miami Permits'}
        </button>
        <button disabled={!!busy} onClick={() => run('/ops/jobs/linking/run', 'Linking')}
          style={{ padding: '10px 14px', border: '1px solid #e5e7eb', borderRadius: 10 }}>
          {busy === 'Linking' ? 'Running…' : 'Run Linking'}
        </button>
        <button disabled={!!busy} onClick={() => run('/ops/jobs/scores/recompute', 'Scores')}
          style={{ padding: '10px 14px', border: '1px solid #e5e7eb', borderRadius: 10 }}>
          {busy === 'Scores' ? 'Running…' : 'Recompute Scores'}
        </button>
      </div>

      {err && (
        <div style={{ padding: 12, border: '1px solid #fecaca', background: '#fff1f2', color: '#991b1b', borderRadius: 10, marginBottom: 16 }}>
          <b>Error:</b> {err}
        </div>
      )}

      <h3 style={{ marginTop: 0 }}>Recent jobs</h3>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '1px solid #e5e7eb' }}>
              <th style={{ padding: 8 }}>Created</th>
              <th style={{ padding: 8 }}>Type</th>
              <th style={{ padding: 8 }}>Status</th>
              <th style={{ padding: 8 }}>Task ID</th>
              <th style={{ padding: 8 }}>Started</th>
              <th style={{ padding: 8 }}>Finished</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map(j => (
              <tr key={j.job_run_id} style={{ borderBottom: '1px solid #f3f4f6' }}>
                <td style={{ padding: 8, whiteSpace: 'nowrap' }}>{j.created_at}</td>
                <td style={{ padding: 8 }}>{j.job_type}</td>
                <td style={{ padding: 8 }}>{j.status}</td>
                <td style={{ padding: 8, fontFamily: 'ui-monospace', fontSize: 12 }}>{j.task_id || ''}</td>
                <td style={{ padding: 8, whiteSpace: 'nowrap' }}>{j.started_at || ''}</td>
                <td style={{ padding: 8, whiteSpace: 'nowrap' }}>{j.finished_at || ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </OpsLayout>
  );
}
