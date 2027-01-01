/**
 * Even playback of a video that is being counted at a chosen speed. Pictures arrive in small groups, so they are shown a
 * moment later, each at its own time. All times are seconds of the video.
 */
const DELAY_S = 1.0; // real seconds between a picture's arrival and its turn
const JUMP_S = 5.0;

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
  const behind = newest - position;
  // a little faster or slower, so that the distance stays right without a visible jump
  const pace = behind > 1.8 * delay ? 1.15 : behind < 0.5 * delay ? 0.85 : 1;
  return Math.min(newest, Math.max(first, position + elapsed * speed * pace));
}
