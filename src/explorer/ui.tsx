import type { ReactNode } from 'react';
import type { IfraHit } from './data';

export function Section({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section className="mb-6">
      <h2 className="mb-2 text-[11px] uppercase tracking-[0.08em] opacity-50">{label}</h2>
      {children}
    </section>
  );
}

export function Header({ title, meta }: { title: string; meta?: string }) {
  return (
    <div className="mb-7 border-b-4 border-black pb-4">
      <h1 className="text-[28px] leading-tight font-bold">{title}</h1>
      {meta && <p className="mt-4 text-xs italic opacity-70">{meta}</p>}
    </div>
  );
}

const STATUS_LABEL: Record<string, string> = {
  prohibited: 'Prohibited',
  restricted: 'Restricted',
  specification: 'Specification',
  restricted_specification: 'Restricted + specification',
};

function formatLimit(limit: number | null): string {
  if (limit === null) return 'no limit';
  if (limit === 0) return 'not allowed';
  return `max ${limit}%`;
}

export function IfraBox({ hits }: { hits: IfraHit[] | null }) {
  if (!hits) return null;
  return (
    <Section label="IFRA (51st amendment)">
      <div className="flex flex-col gap-2">
        {hits.map((h) => (
          <div key={h.name} className="border border-b-4 border-black px-3 py-2 text-xs">
            <div className="font-bold">
              {STATUS_LABEL[h.status] ?? h.status}: {h.name}
            </div>
            {h.reason && <div className="mt-1 opacity-70">{h.reason.toLowerCase()}</div>}
            <div className="mt-1">Fine fragrance: {formatLimit(h.fineFragrance)}</div>
            {h.cas.length > 0 && (
              <div className="mt-1 text-[11px] opacity-50">CAS {h.cas.join(', ')}</div>
            )}
          </div>
        ))}
      </div>
    </Section>
  );
}

export function IfraTag({ hits }: { hits: IfraHit[] | null }) {
  if (!hits) return <>—</>;
  return <>{[...new Set(hits.map((h) => STATUS_LABEL[h.status] ?? h.status))].join(', ')}</>;
}

export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-full items-center justify-center text-[13px] opacity-30">{children}</div>
  );
}
