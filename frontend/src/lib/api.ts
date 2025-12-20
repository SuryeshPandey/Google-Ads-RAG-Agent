export async function analyze(query: string) {
    const r = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ query }),
    });
    if (!r.ok) throw new Error(await r.text());
    return r.json();
  }