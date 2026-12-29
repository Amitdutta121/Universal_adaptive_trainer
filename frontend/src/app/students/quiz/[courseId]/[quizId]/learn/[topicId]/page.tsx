import { StudyQuizGate } from "../../../../../study/study-quiz-gate";
import { StudentQuizLearnScreen } from "../../../../quiz-screens";

export default async function StudentQuizLearnPage({
  params,
  searchParams,
}: PageProps<"/students/quiz/[courseId]/[quizId]/learn/[topicId]">) {
  const { courseId, quizId, topicId } = await params;
  const { mode, auto, level } = await searchParams;
  return (
    <StudyQuizGate courseId={Number(courseId)} quizId={Number(quizId)}>
      <StudentQuizLearnScreen
      // A new topic (auto mode moves between them) starts with fresh question state.
      key={`${topicId}:${typeof mode === "string" ? mode : "learn"}:${typeof level === "string" ? level : ""}`}
      courseId={Number(courseId)}
      quizId={Number(quizId)}
      topicId={Number(topicId)}
      mode={typeof mode === "string" ? mode : undefined}
      level={typeof level === "string" ? level : undefined}
        auto={auto === "1"}
      />
    </StudyQuizGate>
  );
}
