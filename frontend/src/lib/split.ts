/** What is left for the first part once the others are taken off. Null if one of them is unclear. */
export function restOf(total: number, others: (number | null)[]): number | null {
  if (others.some((cents) => !cents)) return null;
  return total - others.reduce<number>((sum, cents) => sum + (cents ?? 0), 0);
}

/** An even share for each friend. The odd cent stays with the person who paid. */
export function evenShare(total: number, friends: number): number {
  return Math.floor(total / (friends + 1));
}
