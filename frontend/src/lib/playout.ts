/**
 * Even playback of a video that is being counted at a chosen speed. Pictures arrive in small groups, so they are shown a
 * moment later, each at its own time. All times are seconds of the video.
 */
const DELAY_S = 1.0; // real seconds between a picture's arrival and its turn
const LATE_S = 4.0; // further behind than this: a little faster until it is caught up
const JUMP_S = 8.0;

export function playoutPosition(
  position: number | null,
  elapsed: number, // real seconds since the last call
  first: number,
  newest: number,
  speed: number
): number {
  const delay = DELAY_S * speed;
  if (position === null || newest - position > JUMP_S * Math.max(speed, 1) || position > newest + 0.5) {
    return Math.max(first, newest - delay);
  }
  // Exactly the chosen speed. Only after a hold-up of the connection it runs a little faster, to be up to date again.
  const pace = newest - position > LATE_S * speed ? 1.1 : 1;
  const next = position + elapsed * speed * pace;
  // All pictures were shown: wait for a small store of new ones, instead of stopping again at every picture
  return Math.max(first, next > newest ? newest - delay / 2 : next);
}
