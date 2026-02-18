'use client';

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://localhost:8000';

export function getApiKey(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('OPS_API_KEY');
}

export function setApiKey(key: string) {
  if (typeof window === 'undefined') return;
  localStorage.setItem('OPS_API_KEY', key);
}

export async function opsGet(path: string) {
  const key = getApiKey();
  const res = await fetch(`${API_BASE}${path}`, {
    headers: key ? { 'X-API-Key': key } : {},
    cache: 'no-store',
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function opsPost(path: string) {
  const key = getApiKey();
  const res = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: key ? { 'X-API-Key': key } : {},
    cache: 'no-store',
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function opsPostQuery(path: string, params: Record<string,string>) {
  const qs = new URLSearchParams(params).toString();
  return opsPost(`${path}?${qs}`);
}
