import type { Bar, Song } from '../model/types';
import { barCapacity, barTicks, lengthenedBy, restLengths, ticksToBeats } from './duration';
import { t } from '../i18n';

export type BarIssue = { bar: number; ticks: number; capacity: number; kind: 'short' | 'long' };

/** Every bar whose total doesn't match the time signature. */
export function checkBars(song: Song): BarIssue[] {
  const capacity = barCapacity(song);
  const out: BarIssue[] = [];
  song.bars.forEach((b, i) => {
    const ticks = barTicks(b.events);
    // A pickup bar may be short, but not empty or too long.
    if (ticks < capacity && !(b.pickup && ticks > 0)) out.push({ bar: i, ticks, capacity, kind: 'short' });
    else if (ticks > capacity) out.push({ bar: i, ticks, capacity, kind: 'long' });
  });
  return out;
}

const FRACTIONS: [number, string][] = [[1 / 2, '½'], [1 / 4, '¼'], [3 / 4, '¾'], [1 / 3, '⅓'], [2 / 3, '⅔']];

/** "3", "2½", "1⅓"… */
export function beatsText(n: number): string {
  const whole = Math.floor(n + 1e-9);
  const frac = n - whole;
  const known = FRACTIONS.find(([v]) => Math.abs(frac - v) < 1e-6);
  const f = known ? known[1] : frac > 1e-6 ? `.${String(Math.round(frac * 100)).padStart(2, '0')}` : '';
  return whole === 0 && f ? f : `${whole}${f}`;
}

export function issueMessage(issue: BarIssue, song: Pick<Song, 'beatType'>): string {
  const has = ticksToBeats(issue.ticks, song.beatType);
  const needs = ticksToBeats(issue.capacity, song.beatType);
  const word = (n: number) => (Math.abs(n - 1) < 1e-9 ? t('bar.beat') : t('bar.beats'));
  if (issue.ticks === 0) return t('bar.empty', issue.bar + 1, beatsText(needs), word(needs));
  return t('bar.has', issue.bar + 1, beatsText(has), word(has), beatsText(needs));
}


/** Label for the "fill with rests" fix, e.g. "Add a quarter rest". */
export function fillLabel(issue: BarIssue): string {
  const lengths = restLengths(issue.capacity - issue.ticks);
  const one = lengths[0];
  if (one && lengths.length === 1) {
    const name = t(`dur.${one.duration}`);
    return t('bar.fillOne', one.triplet ? t('dur.triplet', name) : one.dotted ? t('dur.dotted', name) : name);
  }
  return t('bar.fillMany', lengths.length);
}

/** False when the gap is smaller than any rest (triplets can leave a third of a sixteenth). */
export function canFill(issue: BarIssue): boolean {
  return issue.kind === 'short' && restLengths(issue.capacity - issue.ticks).length > 0;
}

/** Only the first or last bar can be a pickup, and only when it has notes and is not too long. */
export function canBePickup(song: Pick<Song, 'bars' | 'beats' | 'beatType'>, barIndex: number): boolean {
  const bar = song.bars[barIndex];
  if (!bar || (barIndex !== 0 && barIndex !== song.bars.length - 1)) return false;
  const ticks = barTicks(bar.events);
  return ticks > 0 && ticks < barCapacity(song);
}

/** The last note can absorb the gap when the new total is a real note length. */
export function canLengthenLast(bar: Bar, issue: BarIssue): boolean {
  const last = bar.events.at(-1);
  if (!last || issue.kind !== 'short') return false;
  return !!lengthenedBy(last, issue.capacity - issue.ticks);
}
