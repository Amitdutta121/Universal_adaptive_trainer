/**
 * `/experiments/notebook-questions` — design prototype of a notebook question type: the generator
 * drafts role-tagged cells, the professor reviews them, the student downloads an `.ipynb`, works
 * in Google Colab and uploads it back. No API, no LLM; grading is mocked.
 */

import type { Metadata } from "next";
import { NotebookQuestionsExperience } from "./notebook-questions-experience";

export const metadata: Metadata = {
  title: "Notebook questions — design prototype",
  description: "Generated notebook questions, worked in Colab and submitted as .ipynb.",
};

export default function NotebookQuestionsExperimentPage() {
  return <NotebookQuestionsExperience />;
}
