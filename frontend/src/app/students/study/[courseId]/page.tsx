import type { Metadata } from "next";
import { StudyScreen } from "../study-screen";

export const metadata: Metadata = { title: "Learning Study" };

export default async function StudyPage({
  params,
  searchParams,
}: PageProps<"/students/study/[courseId]">) {
  const { courseId } = await params;
  const { completed } = await searchParams;
  return (
    <StudyScreen
      courseId={Number(courseId)}
      completed={typeof completed === "string" ? completed : undefined}
    />
  );
}
