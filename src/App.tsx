import { useEffect, useState } from 'react';
import { CompareView } from './explorer/CompareView';
import { DetailView } from './explorer/DetailView';
import { Sidebar } from './explorer/Sidebar';
import { Empty } from './explorer/ui';
import { lookup, type Kind } from './explorer/data';

/** Reads "#materials/rose,jasmine" so a view can be bookmarked or shared. */
function readHash(): { kind: Kind; selected: string[] } {
  const [rawKind, rawIds = ''] = window.location.hash.slice(1).split('/');
  const kind: Kind = rawKind === 'molecules' ? 'molecules' : 'materials';
  const selected = rawIds.split(',').filter((id) => lookup(kind, id));
  return { kind, selected };
}

/** Material explorer: pick one item for its detail, tick two or more to compare. */
export default function App() {
  const [kind, setKind] = useState<Kind>(() => readHash().kind);
  const [selected, setSelected] = useState<string[]>(() => readHash().selected);

  useEffect(() => {
    window.history.replaceState(null, '', `#${kind}/${selected.join(',')}`);
  }, [kind, selected]);

  const toggle = (id: string) =>
    setSelected((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]));

  const changeKind = (next: Kind) => {
    setKind(next);
    setSelected([]);
  };

  return (
    <div className="flex h-full overflow-hidden">
      <Sidebar
        kind={kind}
        onKind={changeKind}
        selected={selected}
        onToggle={toggle}
        onSelectSingle={(id) => setSelected([id])}
        onClear={() => setSelected([])}
      />
      <main className="h-full flex-1 overflow-hidden">
        {selected.length === 0 && (
          <Empty>Select a {kind === 'materials' ? 'material' : 'molecule'} to begin.</Empty>
        )}
        {selected.length === 1 && (
          <DetailView kind={kind} id={selected[0]} selected={selected} onToggle={toggle} />
        )}
        {selected.length > 1 && <CompareView kind={kind} ids={selected} onToggle={toggle} />}
      </main>
    </div>
  );
}
