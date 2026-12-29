import { QuizEditorScreen } from "./quiz-editor-screen";

export default async function QuizEditorPage({
  params,
}: PageProps<"/courses/[courseId]/quizzes/[quizId]">) {
  const { quizId } = await params;
  return <QuizEditorScreen quizId={Number(quizId)} />;
}
