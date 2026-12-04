import { useMemo, useState } from 'react';
import { entities, type Kind } from './data';

interface Props {
  kind: Kind;
  onKind: (kind: Kind) => void;
  selected: string[];
  onToggle: (id: string) => void;
  onSelectSingle: (id: string) => void;
  onClear: () => void;
}

export function Sidebar({ kind, onKind, selected, onToggle, onSelectSingle, onClear }: Props) {
  const [query, setQuery] = useState('');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entities[kind];
    return entities[kind].filter((e) => e.name.toLowerCase().includes(q));
  }, [kind, query]);

  return (
    <aside className="flex h-full w-[280px] shrink-0 flex-col overflow-hidden border-r border-black">
      <div className="flex border-b border-black">
        {(['materials', 'molecules'] as const).map((k) => (
          <button
            key={k}
            type="button"
            onClick={() => onKind(k)}
            className={`flex-1 cursor-pointer py-1.5 text-[11px] uppercase tracking-[0.08em] ${
              k === kind ? 'bg-black text-white' : 'hover:bg-black/5'
            }`}
          >
            {k} ({entities[k].length})
          </button>
        ))}
      </div>

      <div className="border-b border-black p-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={`Search ${kind}…`}
          className="w-full border border-black px-2 py-1.5 outline-none placeholder:text-[#999] focus:outline-2 focus:-outline-offset-2 focus:outline-black"
        />
      </div>

      <ul className="flex-1 overflow-y-auto">
        {filtered.map((e) => {
          const isSelected = selected.includes(e.id);
          return (
            <li
              key={e.id}
              className={`flex items-center gap-2 border-b px-2.5 py-[7px] select-none last:border-b-0 ${
                isSelected ? 'border-black bg-black text-white' : 'border-[#e8e8e8]'
              }`}
            >
              <input
                type="checkbox"
                checked={isSelected}
                onChange={() => onToggle(e.id)}
                className="size-3 shrink-0 cursor-pointer appearance-none border-[1.5px] border-current checked:bg-current"
              />
              <span className="flex-1 cursor-pointer" onClick={() => onSelectSingle(e.id)}>
                {e.name}
              </span>
              <span className="text-[11px] opacity-40">{e.links.length}</span>
            </li>
          );
        })}
      </ul>

      {selected.length > 0 && (
        <div className="border-t border-black px-2 py-1.5">
          <button
            type="button"
            onClick={onClear}
            className="w-full cursor-pointer border border-black px-2 py-[3px] text-xs hover:bg-black hover:text-white"
          >
            Clear ({selected.length})
          </button>
        </div>
      )}
    </aside>
  );
}
