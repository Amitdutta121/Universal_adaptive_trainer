import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { StudentQuizLearnScreen, StudentQuizScreen } from "./quiz-screens";

const answer = vi.fn();
const push = vi.fn();

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn(), push }) }));
// CodeMirror does not run in jsdom: the code editor is a plain textarea here.
vi.mock("@/components/python-code", async (importActual) => ({
  ...(await importActual<typeof import("@/components/python-code")>()),
  PythonCodeEditor: ({ value, onChange }: { value: string; onChange: (v: string) => void }) => (
    <textarea aria-label="Code editor" value={value} onChange={(e) => onChange(e.target.value)} />
  ),
}));
let quiz: Record<string, unknown> = {};
const DEFAULT_QUESTIONS = [
  {
    id: 10,
    question_type: "multiple_choice",
    prompt: "What does `range(3)` yield?",
    options: ["1 2 3", "0 1 2"],
  },
  // Any built type is asked with the adaptive classroom's own input for it.
  {
    id: 11,
    question_type: "output_prediction",
    prompt: "What does this print?",
    code: "print(2 + 2)",
  },
];
// From two subtopics; the student only ever sees the topic.
let topicQuestions: Record<string, unknown>[] = DEFAULT_QUESTIONS;

vi.mock("@/lib/api/quizzes", () => ({
  useStudentQuiz: () => quiz,
  useStudentQuizList: () => ({ isPending: true }),
  useStudentQuizTopic: () => ({
    isPending: false,
    isError: false,
    data: {
      quiz_id: 1,
      quiz_title: "Week 1",
      topic_id: 1,
      topic_name: "Loops",
      questions: topicQuestions,
    },
  }),
  useAnswerQuizQuestion: () => ({
    mutateAsync: answer,
    reset: vi.fn(),
    isPending: false,
    isError: false,
  }),
}));

const PROGRESS_KEY = "quiz-progress:v3:1";

beforeEach(() => {
  answer.mockReset();
  push.mockReset();
  window.localStorage.clear();
  topicQuestions = DEFAULT_QUESTIONS;
  quiz = {
    isPending: false,
    isError: false,
    data: {
      id: 1,
      title: "Week 1",
      description: null,
      course_id: 3,
      course_name: "Intro",
      question_count: 2,
      topics: [
        {
          id: 1,
          name: "Loops",
          description: null,
          question_count: 2,
          subtopics: [
            { id: 5, name: "for loops", description: null, question_count: 1 },
            { id: 6, name: "while loops", description: null, question_count: 1 },
          ],
        },
        { id: 2, name: "Functions", description: null, question_count: 0, subtopics: [] },
      ],
    },
  };
});

describe("StudentQuizScreen", () => {
  it("lists topics only, with Learn, disabled where there are no questions", () => {
    render(<StudentQuizScreen courseId={3} quizId={1} />);
    expect(screen.getByRole("link", { name: /Learn/ })).toHaveAttribute(
      "href",
      "/students/quiz/3/1/learn/1",
    );
    expect(screen.getByRole("button", { name: "Learn" })).toBeDisabled();
    expect(screen.getByText("2 questions")).toBeInTheDocument();
    expect(screen.queryByText("for loops")).not.toBeInTheDocument();
  });

  it("shows the average score and offers Review and Retake on a finished topic", async () => {
    const stored = { explanation: "x", content: {} };
    window.localStorage.setItem(
      PROGRESS_KEY,
      JSON.stringify({
        1: {
          total: 2,
          completed: true,
          answers: {
            10: { ...stored, answer: "1", score: 100, correct: true },
            11: { ...stored, answer: "5", score: 0, correct: false },
          },
        },
      }),
    );
    render(<StudentQuizScreen courseId={3} quizId={1} />);
    expect(await screen.findByText("50%")).toBeInTheDocument();
    expect(screen.getByText("1/2 · 50%")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Review/ })).toHaveAttribute(
      "href",
      "/students/quiz/3/1/learn/1?mode=review",
    );
    expect(screen.getByRole("link", { name: /Retake/ })).toHaveAttribute(
      "href",
      "/students/quiz/3/1/learn/1?mode=retake",
    );
  });

  it("answers a study pre-test once, with no mark, review or retake (ADR-091, ADR-106)", async () => {
    // Course 27's quiz 10 is the study pre-test (`study-config.ts`).
    answer.mockResolvedValue({
      score: null,
      correct: null,
      explanation: "",
      content: {},
      already_answered: true,
      recorded_answer: "1",
    });
    render(<StudentQuizLearnScreen courseId={27} quizId={10} topicId={1} />);
    fireEvent.click(await screen.findByText("0 1 2"));
    fireEvent.click(screen.getByRole("button", { name: /Submit answer/ }));
    expect(await screen.findByText("Answer recorded")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/correct|Not quite/i);
    // The first answer stands: the browser records the server's, not the one just typed.
    const stored = JSON.parse(window.localStorage.getItem("quiz-progress:v3:10") ?? "{}");
    expect(stored[1].answers[10].answer).toBe("1");

    fireEvent.click(screen.getByRole("button", { name: /Next question/ }));
    answer.mockResolvedValue({
      score: null,
      correct: null,
      explanation: "",
      content: {},
    });
    fireEvent.change(await screen.findByRole("textbox", { name: /answer/i }), {
      target: { value: "4" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Submit answer/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Finish/ }));
    expect(await screen.findByText("Topic complete")).toBeInTheDocument();
    expect(screen.queryByText(/Your score/)).toBeNull();
    expect(screen.queryByRole("link", { name: /Review answers/ })).toBeNull();
    expect(screen.queryByRole("link", { name: /Retake/ })).toBeNull();
  });
});

describe("auto mode", () => {
  function withThirdTopic() {
    const data = quiz.data as { topics: Record<string, unknown>[] };
    data.topics.push({
      id: 3,
      name: "Strings",
      description: null,
      question_count: 1,
      subtopics: [],
    });
  }

  it("starts at the first unfinished topic from the quiz page", () => {
    render(<StudentQuizScreen courseId={3} quizId={1} />);
    expect(screen.getByRole("link", { name: /Start auto mode/ })).toHaveAttribute(
      "href",
      "/students/quiz/3/1/learn/1?auto=1",
    );
  });

  it("goes from a topic's last question straight to the next topic with questions", async () => {
    withThirdTopic();
    topicQuestions = [DEFAULT_QUESTIONS[0]];
    answer.mockResolvedValueOnce({
      score: 100,
      correct: true,
      explanation: "Stops before 3.",
      content: { options: ["1 2 3", "0 1 2"], correct_option_index: 1 },
    });
    render(<StudentQuizLearnScreen courseId={3} quizId={1} topicId={1} auto />);
    expect(screen.getByText("Auto mode")).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("radio", { name: /0 1 2/ }));
    fireEvent.click(screen.getByRole("button", { name: /Check answer/ }));
    // Topic 2 has no questions, so auto mode skips it.
    fireEvent.click(await screen.findByRole("button", { name: /Next topic: Strings/ }));
    expect(push).toHaveBeenCalledWith("/students/quiz/3/1/learn/3?auto=1");
  });

  it("returns to the quiz after the last topic", async () => {
    topicQuestions = [DEFAULT_QUESTIONS[0]];
    answer.mockResolvedValueOnce({ score: 0, correct: false, explanation: "x", content: {} });
    render(<StudentQuizLearnScreen courseId={3} quizId={1} topicId={1} auto />);
    fireEvent.click(await screen.findByRole("radio", { name: /1 2 3/ }));
    fireEvent.click(screen.getByRole("button", { name: /Check answer/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Finish/ }));
    expect(push).toHaveBeenCalledWith("/students/quiz/3/1");
  });
});

describe("StudentQuizLearnScreen", () => {
  it("asks the topic's questions together with static feedback, then scores the topic", async () => {
    answer.mockResolvedValueOnce({
      score: 0,
      correct: false,
      explanation: "Stops before 3.",
      content: { options: ["1 2 3", "0 1 2"], correct_option_index: 1 },
    });
    answer.mockResolvedValueOnce({
      score: 100,
      correct: true,
      explanation: "Addition first.",
      content: { code: "print(2 + 2)", expected_output: "4" },
    });
    render(<StudentQuizLearnScreen courseId={3} quizId={1} topicId={1} />);

    expect(screen.queryByText("Stops before 3.")).not.toBeInTheDocument();
    fireEvent.click(await screen.findByRole("radio", { name: /1 2 3/ }));
    fireEvent.click(screen.getByRole("button", { name: /Check answer/ }));
    await waitFor(() => expect(screen.getByText("Stops before 3.")).toBeInTheDocument());
    // Not a study quiz: nothing is recorded for a participant.
    expect(answer).toHaveBeenCalledWith({
      quizId: 1,
      questionId: 10,
      answer: "0",
      secondsOnQuestion: expect.any(Number),
    });
    expect(screen.getByText("Not quite")).toBeInTheDocument();
    // The adaptive classroom's own multiple-choice review marks both options.
    expect(screen.getByText("Correct answer")).toBeInTheDocument();
    expect(screen.getByText("Your answer")).toBeInTheDocument();

    // The trail opens an answered question in the side panel, as the adaptive session does.
    fireEvent.click(screen.getByRole("button", { name: "Q1 · incorrect" }));
    expect(await screen.findByRole("heading", { name: "Question 1" })).toBeInTheDocument();
    expect(screen.getByText("Incorrect")).toBeInTheDocument();
    fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
    await waitFor(() =>
      expect(screen.queryByRole("heading", { name: "Question 1" })).not.toBeInTheDocument(),
    );

    fireEvent.click(screen.getByRole("button", { name: /Next question/ }));
    expect(screen.getByText("Output prediction")).toBeInTheDocument();
    expect(screen.getByTestId("question-code")).toHaveTextContent("print(2 + 2)");
    fireEvent.change(screen.getByPlaceholderText("Type the exact output"), {
      target: { value: "4" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Check answer/ }));
    await waitFor(() => expect(screen.getByText("Correct")).toBeInTheDocument());
    expect(answer).toHaveBeenLastCalledWith({
      quizId: 1,
      questionId: 11,
      answer: "4",
      secondsOnQuestion: expect.any(Number),
    });
    expect(screen.getByText("Expected output")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /See score/ }));
    expect(screen.getByText("Your score: 1 of 2 correct · 50%.")).toBeInTheDocument();
    expect(JSON.parse(window.localStorage.getItem(PROGRESS_KEY) ?? "{}")["1"].completed).toBe(true);
  });

  it("lets a wrong code-completion answer be retried, holding the solution back", async () => {
    topicQuestions = [
      {
        id: 12,
        question_type: "code_completion",
        response_type: "code_editor",
        prompt: "Fill in the blank.",
        starter_code: "x = 4\nprint(____)",
        code_language: "python",
      },
    ];
    const wrong = {
      score: 0,
      correct: false,
      passed_tests: 0,
      total_tests: 1,
      explanation: "Add one to x.",
      content: { reference_solution: "x = 4\nprint(x + 1)" },
    };
    answer.mockResolvedValueOnce(wrong);
    answer.mockResolvedValueOnce({ ...wrong, score: 100, correct: true, passed_tests: 1 });
    render(<StudentQuizLearnScreen courseId={3} quizId={1} topicId={1} />);

    const editor = await screen.findByLabelText("Code editor");
    await waitFor(() => expect(editor).toHaveValue("x = 4\nprint(____)"));
    fireEvent.change(editor, { target: { value: "x = 4\nprint(x)" } });
    fireEvent.click(screen.getByRole("button", { name: /Check answer/ }));

    // Wrong: the solution and explanation stay hidden while a retry is on offer.
    await waitFor(() => expect(screen.getByText("Not quite")).toBeInTheDocument());
    expect(screen.queryByText("Reference solution")).not.toBeInTheDocument();
    expect(screen.queryByText("Add one to x.")).not.toBeInTheDocument();

    // Try again reopens the editor with the student's own code.
    fireEvent.click(screen.getByRole("button", { name: /Try again/ }));
    const reopened = screen.getByLabelText("Code editor");
    expect(reopened).toHaveValue("x = 4\nprint(x)");
    fireEvent.change(reopened, { target: { value: "x = 4\nprint(x + 1)" } });
    fireEvent.click(screen.getByRole("button", { name: /Check answer/ }));
    await waitFor(() => expect(screen.getByText("Correct")).toBeInTheDocument());
    expect(answer).toHaveBeenLastCalledWith({
      quizId: 1,
      questionId: 12,
      answer: "x = 4\nprint(x + 1)",
      secondsOnQuestion: expect.any(Number),
    });
    expect(screen.getByText("· attempt 2")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Try again/ })).not.toBeInTheDocument();
  });

  it("ends the retries once the solution is shown", async () => {
    topicQuestions = [
      {
        id: 12,
        question_type: "code_completion",
        response_type: "code_editor",
        prompt: "Fill in the blank.",
        starter_code: "print(____)",
        code_language: "python",
      },
    ];
    answer.mockResolvedValueOnce({
      score: 0,
      correct: false,
      explanation: "Print five.",
      content: { reference_solution: "print(5)" },
    });
    render(<StudentQuizLearnScreen courseId={3} quizId={1} topicId={1} />);
    fireEvent.change(await screen.findByLabelText("Code editor"), {
      target: { value: "print(4)" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Check answer/ }));
    fireEvent.click(await screen.findByRole("button", { name: /Show solution/ }));
    expect(screen.getByText("Reference solution")).toBeInTheDocument();
    expect(screen.getByText("Print five.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Try again/ })).not.toBeInTheDocument();
  });
});
