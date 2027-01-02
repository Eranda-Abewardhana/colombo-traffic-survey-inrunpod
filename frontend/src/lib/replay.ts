import { HistoryTimelineEvent } from "@/types/pipeline";

export type MomentCounts = Record<string, number>;

export interface MomentTable {
  in: MomentCounts[];
  out: MomentCounts[];
  internal: MomentCounts[];
  external: MomentCounts[];
  movements: MomentCounts[]; // junctions: vehicles per movement, for example { M5: 12 }
}

/** Number of sorted events that happened up to this moment of the recording. */
export function countEventsUpTo(events: HistoryTimelineEvent[], currentTime: number): number {
  let lo = 0;
  let hi = events.length;
  const target = currentTime + 0.02; // slight 20ms frame tolerance
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (events[mid].p_s <= target) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }
  return lo;
}

/** Time of day at a moment of the recording, worked out from a counted vehicle. */
export function clockAt(events: HistoryTimelineEvent[], currentTime: number): string | null {
  const ev = events[Math.max(0, countEventsUpTo(events, currentTime) - 1)];
  const parts = ev?.clock.split(":").map(Number) || [];
  if (parts.length !== 3 || parts.some(Number.isNaN)) return null;
  const start = parts[0] * 3600 + parts[1] * 60 + parts[2] - Math.round(ev.t_s);
  const s = (start + Math.round(currentTime + ev.t_s - ev.p_s) + 86400) % 86400;
  return [s / 3600, (s / 60) % 60, s % 60].map((v) => String(Math.floor(v)).padStart(2, "0")).join(":");
}

/** Counts after every event, so the counts of any moment are a single lookup. */
export function momentTable(events: HistoryTimelineEvent[]): MomentTable {
  const zero = (): MomentCounts => ({ Car: 0, Van: 0, Motorbike: 0, "Three-wheel": 0, Bus: 0, Freight: 0, Total: 0 });
  const table: MomentTable = { in: [zero()], out: [zero()], internal: [zero()], external: [zero()], movements: [{}] };
  events.forEach((ev, i) => {
    const way = ev.dir === "in" || ev.dir === "internal" || ev.dir === "external" ? ev.dir : "out";
    const made = table.movements[i];
    table.movements.push(ev.mv ? { ...made, [ev.mv]: (made[ev.mv] || 0) + 1 } : made);
    (["in", "out", "internal", "external"] as const).forEach((key) => {
      const before = table[key][i];
      table[key].push(
        key === way ? { ...before, [ev.cat]: (before[ev.cat] || 0) + 1, Total: before.Total + 1 } : before
      );
    });
  });
  return table;
}
