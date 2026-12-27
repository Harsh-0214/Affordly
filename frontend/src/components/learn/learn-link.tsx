import Link from "next/link";
import { Icon } from "../ui/icon";

/** A way from a page with numbers to the lesson that explains them. */
export function LearnLink({ lesson, children }: { lesson?: string; children: string }) {
  return (
    <Link
      href={lesson ? `/learn/${lesson}` : "/learn"}
      className="mt-3 inline-flex min-h-11 items-center gap-2 font-semibold text-accent underline underline-offset-4"
    >
      <Icon name="learn" />
      {children}
    </Link>
  );
}
