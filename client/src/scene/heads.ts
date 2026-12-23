import type { Player } from '@gog/shared';

/**
 * Where each commander's head is on the screen, in CSS pixels. The scene writes it every frame and
 * the speech bubbles read it. Null while a commander is absent or behind the camera.
 */
export const heads: Record<Player, { x: number; y: number } | null> = { 0: null, 1: null };
