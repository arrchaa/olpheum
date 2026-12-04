import raw from '../../data/explorer.json';

export interface IfraHit {
  name: string;
  status: string;
  reason: string | null;
  fineFragrance: number | null;
  cas: string[];
}

export interface Material {
  id: string;
  name: string;
  category: string;
  origin: string | null;
  smell: string[];
  status: string | null;
  molecules: string[];
  ifra: IfraHit[] | null;
}

export interface Molecule {
  id: string;
  name: string;
  family: string;
  note: string | null;
  smell: string[];
  foundIn: string[];
  ifra: IfraHit[] | null;
}

export type Kind = 'materials' | 'molecules';

/** A material or molecule seen generically: something with a name that links to the other kind. */
export interface Entity {
  id: string;
  name: string;
  links: string[];
}

export const materials = raw.materials as Record<string, Material>;
export const molecules = raw.molecules as Record<string, Molecule>;

const byName = (a: Entity, b: Entity) => a.name.localeCompare(b.name);

export const entities: Record<Kind, Entity[]> = {
  materials: Object.values(materials)
    .map((m) => ({ id: m.id, name: m.name, links: m.molecules }))
    .sort(byName),
  molecules: Object.values(molecules)
    .map((m) => ({ id: m.id, name: m.name, links: m.foundIn }))
    .sort(byName),
};

export function other(kind: Kind): Kind {
  return kind === 'materials' ? 'molecules' : 'materials';
}

export function lookup(kind: Kind, id: string): Entity | undefined {
  return entities[kind].find((e) => e.id === id);
}

/** Other entities of the same kind that share links with this one, most shared first. */
export function related(kind: Kind, id: string) {
  const self = lookup(kind, id);
  if (!self) return [];
  const mine = new Set(self.links);
  return entities[kind]
    .filter((e) => e.id !== id)
    .map((e) => ({ entity: e, shared: e.links.filter((l) => mine.has(l)) }))
    .filter((r) => r.shared.length > 0)
    .sort(
      (a, b) => b.shared.length - a.shared.length || a.entity.name.localeCompare(b.entity.name)
    );
}

export function linkName(kind: Kind, linkId: string): string {
  return lookup(other(kind), linkId)?.name ?? linkId;
}

export function smellOf(kind: Kind, id: string): string {
  const item = kind === 'materials' ? materials[id] : molecules[id];
  return item?.smell.join(', ') || '—';
}
