import {
  ArrowDownToLine,
  ArrowRight,
  ArrowRightLeft,
  Banknote,
  BriefcaseBusiness,
  Bus,
  CalendarClock,
  CalendarDays,
  ChartNoAxesCombined,
  Check,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  CircleHelp,
  Clapperboard,
  Clock,
  CreditCard,
  Delete,
  Ellipsis,
  FileText,
  Flag,
  Gift,
  GraduationCap,
  HeartPulse,
  House,
  KeyRound,
  Umbrella,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  type LucideIcon,
  MessageCircle,
  Moon,
  Percent,
  PiggyBank,
  Plane,
  Plug,
  Plus,
  ReceiptText,
  Repeat,
  RotateCcw,
  Scale,
  Scissors,
  Settings,
  ShieldCheck,
  ShoppingBag,
  ShoppingBasket,
  SlidersHorizontal,
  Star,
  Store,
  Sun,
  Tag,
  ThumbsDown,
  ThumbsUp,
  TriangleAlert,
  TrendingUp,
  Trophy,
  Utensils,
  Wallet,
  X,
} from "lucide-react";

const ICONS = {
  overview: ChartNoAxesCombined,
  spending: ReceiptText,
  ask: MessageCircle,
  learn: GraduationCap,
  tip: Lightbulb,
  afford: ShieldCheck,
  budget: SlidersHorizontal,
  scale: Scale,
  months: CalendarDays,
  calendar: CalendarClock,
  star: Star,
  trophy: Trophy,
  invest: TrendingUp,
  plus: Plus,
  left: ChevronLeft,
  right: ChevronRight,
  arrow: ArrowRight,
  up: ChevronUp,
  down: ChevronDown,
  file: FileText,
  layout: LayoutDashboard,
  alert: TriangleAlert,
  accounts: Wallet,
  savings: PiggyBank,
  shop: Store,
  card: CreditCard,
  goals: Flag,
  house: KeyRound,
  import: ArrowDownToLine,
  settings: Settings,
  more: Ellipsis,
  exit: LogOut,
  sun: Sun,
  moon: Moon,
  check: Check,
  clock: Clock,
  cross: X,
  good: ThumbsUp,
  bad: ThumbsDown,
  repeat: Repeat,
  back: RotateCcw,
  erase: Delete,
} satisfies Record<string, LucideIcon>;

/** One for each built-in category. A person's own categories share a tag. */
const CATEGORY_ICONS: Record<string, LucideIcon> = {
  housing: House,
  groceries: ShoppingBasket,
  dining: Utensils,
  transport: Bus,
  utilities: Plug,
  insurance: Umbrella,
  health: HeartPulse,
  subscriptions: Repeat,
  shopping: ShoppingBag,
  entertainment: Clapperboard,
  personal: Scissors,
  education: GraduationCap,
  travel: Plane,
  giving: Gift,
  fees: Percent,
  uncategorized: CircleHelp,
  pay: BriefcaseBusiness,
  income: Banknote,
  transfers: ArrowRightLeft,
};

export type IconName = keyof typeof ICONS;

/** Always decoration. The words beside an icon carry the meaning. */
export function Icon({
  name,
  className = "size-5",
  draw = false,
}: {
  name: IconName;
  className?: string;
  draw?: boolean;
}) {
  const Shape = ICONS[name];
  return <Shape aria-hidden className={`shrink-0 ${draw ? "drawn" : ""} ${className}`} />;
}

export function CategoryIcon({
  category,
  className = "bg-tint text-accent",
}: {
  category: string;
  className?: string;
}) {
  const Shape = CATEGORY_ICONS[category] ?? Tag;
  const colour = category === "uncategorized" ? "bg-wait-pale text-wait" : className;
  return (
    <span
      aria-hidden
      className={`flex size-10 shrink-0 items-center justify-center rounded-sm ${colour}`}
    >
      <Shape className="size-5" />
    </span>
  );
}
