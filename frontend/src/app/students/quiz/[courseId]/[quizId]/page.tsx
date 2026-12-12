import { StudyQuizGate } from "../../../study/study-quiz-gate";
import { StudentQuizScreen } from "../../quiz-screens";

export default async function StudentQuizPage({
  params,
}: PageProps<"/students/quiz/[courseId]/[quizId]">) {
  const { courseId, quizId } = await params;
  return (
    <StudyQuizGate courseId={Number(courseId)} quizId={Number(quizId)}>
      <StudentQuizScreen courseId={Number(courseId)} quizId={Number(quizId)} />
    </StudyQuizGate>
  );
}
