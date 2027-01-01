/**
 * Even playback of a video that is being counted at a chosen speed. Pictures arrive in small groups, so they are shown a
 * moment later, each at its own time. All times are seconds of the video.
 */
export const DELAY_S = 1.0; // real seconds between a picture's arrival and its turn
const LATE_S = 4.0; // further behind than this: a little faster until it is caught up
const JUMP_S = 8.0;

export interface Playout {
  sec: number;
  holding: boolean; // all pictures were shown: stands still until there is a small store of new ones
}

export function playoutPosition(
  before: Playout | null,
  elapsed: number, // real seconds since the last call
  first: number,
  newest: number,
  speed: number
): Playout {
  const delay = DELAY_S * speed;
  const position = before?.sec ?? null;
  if (position === null || newest - position > JUMP_S * Math.max(speed, 1) || position > newest + 0.5) {
    return { sec: Math.max(first, newest - delay), holding: false };
  }
  if (before?.holding && newest - position < delay / 2) return { sec: position, holding: true };
  // Exactly the chosen speed. Only after a hold-up of the connection it runs a little faster, to be up to date again.
  const pace = newest - position > LATE_S * speed ? 1.1 : 1;
  const next = position + elapsed * speed * pace;
  // Never backwards: the clock and the counts on the card would go back too
  return { sec: Math.max(first, Math.min(next, newest)), holding: next > newest };
}
