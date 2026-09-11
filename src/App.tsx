import { useState } from 'react';

/**
 * Placeholder page. Its only job is to prove React, TypeScript and Tailwind
 * are wired up correctly — replace it with the real Olpheum site.
 */
export default function App() {
  const [count, setCount] = useState(0);

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-slate-950 p-8 text-slate-100">
      <h1 className="text-5xl font-semibold tracking-tight">Olpheum</h1>

      <p className="max-w-md text-center text-slate-400">
        A perfume recommendation experience. This is a placeholder page — the scaffold works.
      </p>

      <button
        type="button"
        onClick={() => setCount((current) => current + 1)}
        className="rounded-full bg-slate-100 px-5 py-2 font-medium text-slate-950 transition hover:bg-white"
      >
        Clicked {count} {count === 1 ? 'time' : 'times'}
      </button>
    </main>
  );
}
