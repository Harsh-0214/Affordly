import type { Metadata } from "next";
import { LessonPage } from "@/components/learn/lesson";

export const metadata: Metadata = { title: "Learn" };

export default async function Page({ params }: { params: Promise<{ lesson: string }> }) {
  return <LessonPage id={(await params).lesson} />;
}
