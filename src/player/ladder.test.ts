import { describe, expect, it } from 'vitest';
import { bumpy, defaultLoopRange, ladderStartSpeed, loopDone, normalizeLadder, startLadder } from './ladder';

describe('speed ladder', () => {
  const cfg = { step: 5, every: 2, goal: 70 };
  it('adds 5% every 2 clean loops up to the goal', () => {
    let s = startLadder(60);
    s = loopDone(s, cfg); expect(s.speed).toBe(60);
    s = loopDone(s, cfg); expect(s.speed).toBe(65);
    s = loopDone(s, cfg); s = loopDone(s, cfg); expect(s.speed).toBe(70);
    s = loopDone(s, cfg); s = loopDone(s, cfg); expect(s.speed).toBe(70);
    expect(s.loops).toBe(6);
    expect(s.start).toBe(60);
  });
  it('restarts the streak after a bumpy loop', () => {
    let s = loopDone(startLadder(50), cfg);
    s = bumpy(s);
    s = loopDone(s, cfg); expect(s.speed).toBe(50);
    s = loopDone(s, cfg); expect(s.speed).toBe(55);
  });
  it('normalises stored settings', () => {
    expect(normalizeLadder({ step: 7, every: '2', goal: 999 })).toEqual({ step: 5, every: 2, goal: 150 });
    expect(normalizeLadder(null)).toEqual({ step: 5, every: 2, goal: 100 });
  });
  it('starts the ladder below the goal', () => {
    expect(ladderStartSpeed(100, 100)).toBe(80);
    expect(ladderStartSpeed(120, 100)).toBe(80);
    expect(ladderStartSpeed(60, 100)).toBe(60);
    expect(ladderStartSpeed(40, 30)).toBe(25);
    expect(ladderStartSpeed(25, 25)).toBe(25);
  });
});

describe('default loop range', () => {
  const parts = [{ firstBar: 0, lastBar: 7 }, { firstBar: 8, lastBar: 15 }];
  it('takes up to 4 bars from the given bar', () => {
    expect(defaultLoopRange(parts, 0, 16)).toEqual({ first: 0, last: 3 });
    expect(defaultLoopRange(parts, 9, 16)).toEqual({ first: 9, last: 12 });
  });
  it('stops at the end of the part and of the song', () => {
    expect(defaultLoopRange(parts, 6, 16)).toEqual({ first: 6, last: 7 });
    expect(defaultLoopRange(parts, 15, 16)).toEqual({ first: 15, last: 15 });
    expect(defaultLoopRange([], 1, 2)).toEqual({ first: 1, last: 1 });
  });
  it('clamps bars outside the song', () => {
    expect(defaultLoopRange(parts, 99, 16)).toEqual({ first: 15, last: 15 });
    expect(defaultLoopRange(parts, -3, 16)).toEqual({ first: 0, last: 3 });
    expect(defaultLoopRange([], 0, 0)).toEqual({ first: 0, last: 0 });
  });
});
