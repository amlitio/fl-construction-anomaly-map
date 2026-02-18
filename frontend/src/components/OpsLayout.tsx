'use client';

import Link from 'next/link';
import { ReactNode } from 'react';

export default function OpsLayout({ children }: { children: ReactNode }) {
  return (
    <div style={{ fontFamily: 'system-ui, -apple-system, Segoe UI, Roboto, Arial' }}>
      <div style={{ padding: 12, borderBottom: '1px solid #e5e7eb', display: 'flex', gap: 16, alignItems: 'center' }}>
        <div style={{ fontWeight: 700 }}>Ops Console</div>
        <Link href="/ops">Dashboard</Link>
        <Link href="/ops/review/license-entity">Review: License↔Entity</Link>
        <Link href="/ops/review/permit-license">Review: Permit↔License</Link>
        <div style={{ marginLeft: 'auto', fontSize: 12, color: '#6b7280' }}>
          Requires <code style={{ fontFamily: 'ui-monospace', padding: '2px 6px', border: '1px solid #e5e7eb', borderRadius: 6 }}>X-API-Key</code>
        </div>
      </div>
      <div style={{ padding: 16 }}>{children}</div>
    </div>
  );
}
