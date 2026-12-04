import { materials, molecules, linkName, related, type Kind } from './data';
import { Header, IfraBox, IfraTag, Section } from './ui';

interface Props {
  kind: Kind;
  id: string;
  selected: string[];
  onToggle: (id: string) => void;
}

export function DetailView({ kind, id, selected, onToggle }: Props) {
  return (
    <div className="h-full overflow-y-auto p-7">
      {kind === 'materials' ? <MaterialBody id={id} /> : <MoleculeBody id={id} />}
      <RelatedCards kind={kind} id={id} selected={selected} onToggle={onToggle} />
    </div>
  );
}

function MaterialBody({ id }: { id: string }) {
  const m = materials[id];
  return (
    <>
      <Header title={m.name} meta={[m.category, m.origin].filter(Boolean).join(' — ')} />
      <IfraBox hits={m.ifra} />
      {m.smell.length > 0 && (
        <Section label="Smell profile">
          <p className="text-xs leading-relaxed">{m.smell.join(', ')}</p>
        </Section>
      )}
      {m.status && (
        <Section label="Modern status">
          <p className="text-xs leading-relaxed">{m.status}</p>
        </Section>
      )}
      <Section label="Aroma molecules">
        {m.molecules.length === 0 ? (
          <p className="text-xs opacity-50">No molecules recorded for this material yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Molecule</th>
                <th>Smell</th>
                <th>Family</th>
                <th>Note</th>
                <th>IFRA</th>
              </tr>
            </thead>
            <tbody>
              {m.molecules.map((mid) => {
                const mol = molecules[mid];
                return (
                  <tr key={mid}>
                    <td>{mol.name}</td>
                    <td>{mol.smell.join(', ')}</td>
                    <td>{mol.family}</td>
                    <td>{mol.note ?? '—'}</td>
                    <td>
                      <IfraTag hits={mol.ifra} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </Section>
    </>
  );
}

function MoleculeBody({ id }: { id: string }) {
  const m = molecules[id];
  return (
    <>
      <Header title={m.name} meta={[m.family, m.note].filter(Boolean).join(' — ')} />
      <IfraBox hits={m.ifra} />
      <Section label="Smell">
        <p className="text-xs leading-relaxed">{m.smell.join(', ')}</p>
      </Section>
      <Section label="Found in">
        <table>
          <thead>
            <tr>
              <th>Material</th>
              <th>Category</th>
              <th>IFRA</th>
            </tr>
          </thead>
          <tbody>
            {m.foundIn.map((mid) => {
              const mat = materials[mid];
              return (
                <tr key={mid}>
                  <td>{mat.name}</td>
                  <td>{mat.category}</td>
                  <td>
                    <IfraTag hits={mat.ifra} />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </Section>
    </>
  );
}

function RelatedCards({ kind, id, selected, onToggle }: Props) {
  const rel = related(kind, id);
  if (rel.length === 0) return null;
  const label = kind === 'materials' ? 'Materials sharing molecules' : 'Molecules found alongside';

  return (
    <Section label={label}>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(190px,1fr))] gap-2">
        {rel.map(({ entity, shared }) => {
          const isSelected = selected.includes(entity.id);
          return (
            <div
              key={entity.id}
              className="flex flex-col gap-1.5 border border-b-4 border-black px-3 py-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="leading-snug font-bold">{entity.name}</span>
                <button
                  type="button"
                  onClick={() => onToggle(entity.id)}
                  title={isSelected ? 'Remove from selection' : 'Add to selection'}
                  className={`flex size-[22px] shrink-0 cursor-pointer items-center justify-center border border-black text-sm leading-none hover:bg-black hover:text-white ${
                    isSelected ? 'bg-black text-white' : ''
                  }`}
                >
                  {isSelected ? '✓' : '+'}
                </button>
              </div>
              <span className="text-[11px] font-bold tracking-[0.03em]">
                {shared.length} shared
              </span>
              <div className="text-[11px] leading-snug">
                {shared.map((l) => linkName(kind, l)).join(', ')}
              </div>
            </div>
          );
        })}
      </div>
    </Section>
  );
}
