import { Fragment, useState } from 'react';
import { linkName, lookup, other, smellOf, type Entity, type Kind } from './data';

interface Props {
  kind: Kind;
  ids: string[];
  onToggle: (id: string) => void;
}

interface Group {
  members: string[];
  links: string[];
}

/** Bucket every linked id by exactly which selected entities contain it (one Venn region each). */
function buildGroups(items: Entity[]): Group[] {
  const byKey = new Map<string, Group>();
  const all = new Set(items.flatMap((i) => i.links));
  for (const link of all) {
    const members = items.filter((i) => i.links.includes(link)).map((i) => i.id);
    const key = members.join(',');
    if (!byKey.has(key)) byKey.set(key, { members, links: [] });
    byKey.get(key)!.links.push(link);
  }
  return [...byKey.values()].sort(
    (a, b) => b.members.length - a.members.length || b.links.length - a.links.length
  );
}

export function CompareView({ kind, ids, onToggle }: Props) {
  const items = ids.map((id) => lookup(kind, id)).filter((e): e is Entity => Boolean(e));
  const groups = buildGroups(items);
  const names = new Map(items.map((i) => [i.id, i.name]));
  const [hovered, setHovered] = useState<string | null>(null);
  const linkKind = other(kind);
  const linkLabel = kind === 'materials' ? 'Molecule' : 'Material';

  const groupLabel = (g: Group) => {
    if (g.members.length === 1) return `Only in ${names.get(g.members[0])}`;
    if (g.members.length === items.length) return `Shared by all ${items.length}`;
    return `Shared by ${g.members.map((m) => names.get(m)).join(' + ')}`;
  };

  return (
    <div className="h-full overflow-y-auto p-7">
      <div className="mb-7 border-b-4 border-black pb-4">
        <h1 className="text-[28px] leading-tight font-bold">
          Comparing {items.length} {kind}
        </h1>
        <div className="mt-4 flex flex-wrap gap-1.5">
          {items.map((i) => (
            <button
              key={i.id}
              type="button"
              onClick={() => onToggle(i.id)}
              className="cursor-pointer border border-black px-2 py-0.5 text-xs hover:bg-black hover:text-white"
            >
              {i.name} ×
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap items-start gap-7">
        {items.length <= 3 && (
          <div className="w-[400px] max-w-full shrink-0">
            <Venn items={items} groups={groups} hovered={hovered} onHover={setHovered} />
          </div>
        )}
        <div className="min-w-[320px] flex-1">
          <table>
            <thead>
              <tr>
                <th>{linkLabel}</th>
                <th>Smell</th>
              </tr>
            </thead>
            <tbody>
              {groups.map((g) => {
                const key = g.members.join(',');
                const lit = hovered === key;
                return (
                  <Fragment key={key}>
                    <tr onMouseEnter={() => setHovered(key)} onMouseLeave={() => setHovered(null)}>
                      <td
                        colSpan={2}
                        className="bg-[#f2f2f2] text-[11px] font-bold uppercase tracking-[0.05em]"
                      >
                        {groupLabel(g)} ({g.links.length})
                      </td>
                    </tr>
                    {g.links.map((l) => (
                      <tr key={l} className={lit ? 'bg-black text-white' : ''}>
                        <td>{linkName(kind, l)}</td>
                        <td>{smellOf(linkKind, l)}</td>
                      </tr>
                    ))}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

const LAYOUT: Record<number, { circles: [number, number][]; r: number }> = {
  2: {
    circles: [
      [150, 190],
      [250, 190],
    ],
    r: 120,
  },
  3: {
    circles: [
      [160, 150],
      [240, 150],
      [200, 225],
    ],
    r: 105,
  },
};

// Where each circle's name goes.
const NAME_POS: Record<number, [number, number][]> = {
  2: [
    [95, 55],
    [305, 55],
  ],
  3: [
    [100, 30],
    [300, 30],
    [200, 352],
  ],
};

// Label position for each region, keyed by which circle indexes it belongs to.
const REGION_POS: Record<number, Record<string, [number, number]>> = {
  2: { '0': [95, 190], '1': [305, 190], '0,1': [200, 190] },
  3: {
    '0': [110, 120],
    '1': [290, 120],
    '2': [200, 295],
    '0,1': [200, 110],
    '0,2': [145, 220],
    '1,2': [255, 220],
    '0,1,2': [200, 175],
  },
};

function Venn({
  items,
  groups,
  hovered,
  onHover,
}: {
  items: Entity[];
  groups: Group[];
  hovered: string | null;
  onHover: (key: string | null) => void;
}) {
  if (items.length < 2) return null;
  const { circles, r } = LAYOUT[items.length];
  const index = new Map(items.map((i, n) => [i.id, n]));
  const pos = REGION_POS[items.length];

  return (
    <svg viewBox="0 0 400 380" className="w-full">
      {circles.map(([cx, cy], n) => (
        <g key={items[n].id}>
          <circle cx={cx} cy={cy} r={r} fill="transparent" stroke="#000" strokeWidth={2} />
          <text
            x={NAME_POS[items.length][n][0]}
            y={NAME_POS[items.length][n][1]}
            textAnchor="middle"
            fontSize={12}
            fontWeight="bold"
          >
            {items[n].name}
          </text>
        </g>
      ))}
      {groups.map((g) => {
        const key = g.members.join(',');
        const at = pos[g.members.map((m) => index.get(m)).join(',')];
        if (!at) return null;
        const lit = hovered === key;
        return (
          <g
            key={key}
            onMouseEnter={() => onHover(key)}
            onMouseLeave={() => onHover(null)}
            className="cursor-default"
          >
            <rect
              x={at[0] - 16}
              y={at[1] - 13}
              width={32}
              height={22}
              fill={lit ? '#000' : '#fff'}
              stroke="#000"
            />
            <text
              x={at[0]}
              y={at[1] + 3}
              textAnchor="middle"
              fontSize={13}
              fill={lit ? '#fff' : '#000'}
            >
              {g.links.length}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
