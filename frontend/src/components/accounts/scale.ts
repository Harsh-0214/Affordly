export const dayNumber = (isoDate: string) => Date.parse(isoDate) / 86_400_000;

const STEPS = [1, 2, 2.5, 5, 10];
const GOAL = 4;

/** Round amounts for the lines behind a chart, lowest first. In cents, never closer than $1.
 *
 * It starts from zero unless that would press the balance into a flat line at the top.
 */
export function ticks(values: number[]): number[] {
  const smallest = Math.min(...values);
  const biggest = Math.max(...values);
  const pad = smallest === biggest ? Math.max(Math.abs(biggest) * 0.1, 100) : 0;
  const high = biggest + pad;
  const fromZero = smallest === 0 || (smallest > 0 && smallest < biggest * 0.7);
  const low = fromZero ? 0 : smallest - pad;
  const rough = Math.max((high - low) / GOAL, 100);
  const size = 10 ** Math.floor(Math.log10(rough));
  const step = Math.round(size * STEPS.find((times) => size * times >= rough)!);
  const first = Math.floor(low / step);
  const last = Math.max(Math.ceil(high / step), first + 1);
  return Array.from({ length: last - first + 1 }, (_, index) => (first + index) * step);
}
