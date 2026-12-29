import { StudentQuizListScreen } from "../quiz-screens";

export default async function StudentQuizListPage({
  params,
}: PageProps<"/students/quiz/[courseId]">) {
  const { courseId } = await params;
  return <StudentQuizListScreen courseId={Number(courseId)} />;
}
