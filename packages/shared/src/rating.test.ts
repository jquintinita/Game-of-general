import { describe, expect, it } from 'vitest';
import { MIN_RATING, Rank, ladderStep, matchWindow, rate } from './index.ts';

describe('rating', () => {
  it('moves both players by the same amount, more for an upset', () => {
    expect(rate(1200, 1200, 1)).toEqual([1216, 1184]);
    expect(rate(1200, 1400, 1)).toEqual([1224, 1376]);
    expect(rate(1400, 1200, 1)).toEqual([1408, 1192]);
    expect(rate(1200, 1200, 0.5)).toEqual([1200, 1200]);
    expect(rate(1200, 1400, 0.5)[0]).toBeGreaterThan(1200);
  });

  it('never drops below the floor', () => {
    expect(rate(MIN_RATING, MIN_RATING, 0)[0]).toBe(MIN_RATING);
  });

  it('gives military ranks', () => {
    expect(ladderStep(1200).rank).toBe(Rank.Private);
    expect(ladderStep(1249).next?.rank).toBe(Rank.Sergeant);
    expect(ladderStep(1250).rank).toBe(Rank.Sergeant);
    expect(ladderStep(2400)).toMatchObject({ rank: Rank.FiveStarGeneral, next: null });
  });

  it('widens the search with time', () => {
    expect(matchWindow(0)).toBe(150);
    expect(matchWindow(60_000)).toBe(1050);
  });
});
