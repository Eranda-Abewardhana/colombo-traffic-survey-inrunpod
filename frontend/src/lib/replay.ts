import { HistoryTimelineEvent } from "@/types/pipeline";

export type MomentCounts = Record<string, number>;

export interface MomentTable {
  in: MomentCounts[];
  out: MomentCounts[];
  internal: MomentCounts[];
  external: MomentCounts[];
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

/** Counts after every event, so the counts of any moment are a single lookup. */
export function momentTable(events: HistoryTimelineEvent[]): MomentTable {
  const zero = (): MomentCounts => ({ Car: 0, Van: 0, Motorbike: 0, "Three-wheel": 0, Bus: 0, Freight: 0, Total: 0 });
  const table: MomentTable = { in: [zero()], out: [zero()], internal: [zero()], external: [zero()] };
  events.forEach((ev, i) => {
    const way = ev.dir === "in" || ev.dir === "internal" || ev.dir === "external" ? ev.dir : "out";
    (Object.keys(table) as (keyof MomentTable)[]).forEach((key) => {
      const before = table[key][i];
      table[key].push(
        key === way ? { ...before, [ev.cat]: (before[ev.cat] || 0) + 1, Total: before.Total + 1 } : before
      );
    });
  });
  return table;
}
