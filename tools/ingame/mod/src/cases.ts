// What a run checks. tools/ingame/run.py fills these in for each run, from the seed (tools/ingame/cases.py).

export interface Spot {
  map: string;            // a map that has the chest (where Link travels to)
  age: string | null;     // the age that map is for, or null for both (a dungeon)
  pos: [number, number, number];
  yaw: number;            // which way it faces, degrees
  later: boolean;         // a chest that only shows up once its room's enemies, switch or puzzle are done
}

export interface Chest {
  name: string;           // the place's name in the spoiler log
  id: string;             // the chest's placement id, 16 hex digits
  spots: Spot[];          // where it is: the child's map first when both ages' maps have it
  expect: string;         // the plan's item
  accept: string[];       // the item names the game may hand over for it
  note: string;
  // ammo that turns into a Blue Rupee when Link has no container for it: what counts as having one, and what it gives
  // without
  ammo?: { owners: string[]; without: string[] };
}

export const chests: readonly Chest[] = [];

export interface SignSpot extends Spot {
  front: boolean;         // it reads from the front only (the back gets Navi's line)
}

export interface Sign {
  name: string;           // the place's name in the spoiler log
  id: string;             // its own flag (and its anchor's name)
  spots: SignSpot[];      // where it is: the child's map first when both ages' maps have it
  expect: string;         // the spoiler's item
  accept: string[];       // the item names the game may hand over for it
  note: string;
  ammo?: { owners: string[]; without: string[] }; // like a chest's: what it gives with no container for it
}

export const signs: readonly Sign[] = [];
