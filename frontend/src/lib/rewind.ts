/** Keeps the last seconds of a live card, so the viewer can step back while counting goes on. */
export interface BufferedFrame<M> {
  sec: number; // moment in the video
  blob: Blob;
  meta: M;
}

const KEEP_S = 30;
const KEEP_WHILE_REWOUND_S = 60; // do not drop what the viewer is looking at
const MAX_FRAMES_PER_S = 20;

export class RewindBuffer<M> {
  private frames: BufferedFrame<M>[] = [];

  get first(): number | null {
    return this.frames.length ? this.frames[0].sec : null;
  }

  get latest(): BufferedFrame<M> | null {
    return this.frames.length ? this.frames[this.frames.length - 1] : null;
  }

  clear(): void {
    this.frames = [];
  }

  push(frame: BufferedFrame<M>, rewound = false): void {
    const last = this.latest;
    if (last && frame.sec < last.sec - 0.5) this.clear(); // the video was started again
    else if (last && frame.sec - last.sec < 0.9 / MAX_FRAMES_PER_S) return;
    this.frames.push(frame);
    const oldest = frame.sec - (rewound ? KEEP_WHILE_REWOUND_S : KEEP_S);
    let drop = 0;
    while (this.frames[drop].sec < oldest) drop++;
    if (drop) this.frames.splice(0, drop);
  }

  /** The first frame that is not earlier. */
  from(sec: number): BufferedFrame<M> | null {
    return this.frames.find((f) => f.sec >= sec) || null;
  }

  /** The frame on screen at this moment: the last one that is not later. */
  at(sec: number): BufferedFrame<M> | null {
    let lo = 0;
    let hi = this.frames.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (this.frames[mid].sec <= sec) lo = mid + 1;
      else hi = mid;
    }
    return this.frames[Math.max(0, lo - 1)] || null;
  }
}
