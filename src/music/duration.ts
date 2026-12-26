import type { Duration, NoteEvent, Song } from '../model/types';

/** Ticks per quarter note (same resolution alphaTab uses). */
export const TPQ = 960;

const BASE: Record<Duration, number> = { whole: 3840, half: 1920, quarter: 960, eighth: 480, sixteenth: 240 };
const DENOM: Record<Duration, number> = { whole: 1, half: 2, quarter: 4, eighth: 8, sixteenth: 16 };

/** A note length as the model stores it. */
export type Length = Pick<NoteEvent, 'duration' | 'dotted' | 'triplet'>;

export function durationTicks(d: Duration, dotted: boolean): number {
  return dotted ? (BASE[d] * 3) / 2 : BASE[d];
}

/** Always a whole number: every (dotted) length divides by 3. */
export function eventTicks(e: Length): number {
  const ticks = durationTicks(e.duration, e.dotted);
  return e.triplet ? (ticks * 2) / 3 : ticks;
}

export function denominator(d: Duration): number {
  return DENOM[d];
}

export function durationFromDenominator(n: number): Duration | undefined {
  return (Object.keys(DENOM) as Duration[]).find((d) => DENOM[d] === n);
}

/** Ticks one bar should hold. */
export function barCapacity(song: Pick<Song, 'beats' | 'beatType'>): number {
  return (song.beats * 4 * TPQ) / song.beatType;
}

export function barTicks(events: readonly NoteEvent[]): number {
  let t = 0;
  for (const e of events) t += eventTicks(e);
  return t;
}

/** All single (optionally dotted) durations, longest first. */
export const DURATION_CHOICES: { duration: Duration; dotted: boolean; ticks: number }[] = (
  ['whole', 'half', 'quarter', 'eighth', 'sixteenth'] as Duration[]
)
  .flatMap((d) => [
    { duration: d, dotted: true, ticks: durationTicks(d, true) },
    { duration: d, dotted: false, ticks: durationTicks(d, false) },
  ])
  .sort((a, b) => b.ticks - a.ticks);

/** Exact duration for a tick count, if one exists. */
export function durationForTicks(ticks: number): { duration: Duration; dotted: boolean } | undefined {
  const c = DURATION_CHOICES.find((x) => x.ticks === ticks);
  return c && { duration: c.duration, dotted: c.dotted };
}

/** Split a gap into the fewest plain rests/notes (greedy, longest first, no dots). */
export function splitTicks(ticks: number): Duration[] {
  const out: Duration[] = [];
  let left = ticks;
  for (const d of ['whole', 'half', 'quarter', 'eighth', 'sixteenth'] as Duration[]) {
    while (left >= BASE[d]) {
      out.push(d);
      left -= BASE[d];
    }
  }
  return out;
}

const TRIPLET_CHOICES: (Length & { ticks: number })[] = (['half', 'quarter', 'eighth', 'sixteenth'] as Duration[]).map((d) => {
  const length: Length = { duration: d, dotted: false, triplet: true };
  return { ...length, ticks: eventTicks(length) };
});

/** Exact triplet length for a tick count, if one exists. */
export function tripletForTicks(ticks: number): Length | undefined {
  const c = TRIPLET_CHOICES.find((x) => x.ticks === ticks);
  return c && { duration: c.duration, dotted: false, triplet: true };
}

/** The length `e` would have with `ticks` added, if it is a real one. Only a triplet note can stay a triplet. */
export function lengthenedBy(e: Length, ticks: number): Length | undefined {
  const total = eventTicks(e) + ticks;
  return durationForTicks(total) ?? (e.triplet ? tripletForTicks(total) : undefined);
}

/**
 * Lengths of the rests that fill a gap: one (dotted) rest when one fits exactly, otherwise the fewest plain rests.
 * A gap left by an unfinished triplet starts with the triplet rest that gets back to the plain grid.
 */
export function restLengths(ticks: number): Length[] {
  const one = durationForTicks(ticks) ?? tripletForTicks(ticks);
  if (one) return [one];
  const grid = BASE.sixteenth;
  if (ticks % grid !== 0) {
    let best: Length[] | undefined;
    for (const { ticks: size, ...length } of TRIPLET_CHOICES) {
      if (size > ticks || (ticks - size) % grid !== 0) continue;
      const all = [length, ...restLengths(ticks - size)];
      if (!best || all.length < best.length) best = all;
    }
    if (best) return best;
  }
  return splitTicks(ticks).map((duration) => ({ duration, dotted: false }));
}

/**
 * Where each triplet group starts and stops (event indexes), for the bracket. A group ends once it holds three of
 * its shortest note, or a multiple of that, or when the triplet notes end.
 */
export function tripletGroups(events: readonly Length[]): { start: number; stop: number }[] {
  const out: { start: number; stop: number }[] = [];
  let start = -1;
  let sum = 0;
  let shortest = Infinity;
  events.forEach((e, i) => {
    if (!e.triplet) return;
    if (start < 0) {
      start = i;
      sum = 0;
      shortest = Infinity;
    }
    const ticks = eventTicks(e);
    sum += ticks;
    shortest = Math.min(shortest, ticks);
    if (sum % (3 * shortest) === 0 || !events[i + 1]?.triplet) {
      out.push({ start, stop: i });
      start = -1;
    }
  });
  return out;
}

/** Beats as a child would count them in this time signature ("3 beats", "2½ beats"). */
export function ticksToBeats(ticks: number, beatType: number): number {
  return ticks / ((4 * TPQ) / beatType);
}
