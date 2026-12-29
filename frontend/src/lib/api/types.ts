/**
 * Readable aliases for the generated backend models.
 *
 * Import these instead of reaching into `schema.d.ts`, so that a rename on the
 * backend surfaces as a compile error in one file rather than fifty.
 */

import type { components } from "./schema";

export type Schemas = components["schemas"];

// Enumerations shared with the backend domain layer.
export type Difficulty = Schemas["Difficulty"];
export type QuestionStatus = Schemas["QuestionStatus"];
export type QuestionType = Schemas["QuestionType"];
export type QuestionKind = Schemas["QuestionKind"];
export type CurriculumStatus = Schemas["CurriculumStatus"];
export type CurriculumItemStatus = Schemas["CurriculumItemStatus"];
export type ConceptConfidence = Schemas["ConceptConfidence"];

// Responses the starter pages already consume.
export type Counts = Schemas["CountsResponse"];
export type Health = Schemas["HealthResponse"];
export type Config = Schemas["ConfigResponse"];
export type QuestionListResponse = Schemas["QuestionListResponse"];
export type QuestionSummary = Schemas["QuestionSummary"];
export type QuestionDetail = Schemas["QuestionDetail"];
export type ReviewQueueResponse = Schemas["ReviewQueueResponse"];
export type CoverageReport = Schemas["CoverageReportResponse"];
export type CoverageCell = Schemas["CoverageCell"];
export type CoverageState = Schemas["CoverageState"];
export type TopicCoverage = Schemas["TopicCoverage"];
export type SubtopicCoverage = Schemas["SubtopicCoverage"];
export type CoverageTargetRef = Schemas["CoverageTargetRef"];
export type GenerationRunResponse = Schemas["GenerationRunResponse"];
export type GenerateBatchResponse = Schemas["GenerateBatchResponse"];
export type Job = Schemas["JobOut"];
export type JudgeRerunPreview = Schemas["JudgeRerunPreviewOut"];
export type StudentListResponse = Schemas["StudentListResponse"];
export type StudentRosterRow = Schemas["StudentRosterRowOut"];
export type ClassSummary = Schemas["ClassSummaryOut"];
export type ClassWeaknessCell = Schemas["ClassWeaknessCellOut"];
export type StudentOut = Schemas["StudentOut"];
export type StudentIdentityOut = Schemas["StudentIdentityOut"];
export type StudentResumeOut = Schemas["StudentResumeOut"];
export type StudentProgressOut = Schemas["StudentProgressOut"];
export type TrainingSessionOut = Schemas["TrainingSessionOut"];
export type AttemptOut = Schemas["AttemptOut"];
export type AnsweredOut = Schemas["AnsweredOut"];
export type ServedQuestionOut = Schemas["ServedQuestionOut"];
export type QuestionFigure = NonNullable<ServedQuestionOut["figure"]>;
/** What a blueprint question gives the student to read beside the prompt (ADR-086). */
export type Stimulus = NonNullable<ServedQuestionOut["stimulus"]>;
/** How a question is answered: the widget the student sees (ADR-086). */
export type ResponseType = NonNullable<ServedQuestionOut["response_type"]>;
export type QuestionSetListResponse = Schemas["QuestionSetListResponse"];
export type QuestionSetOut = Schemas["QuestionSetOut"];
export type BookListResponse = Schemas["BookListResponse"];
export type BookSummary = Schemas["BookSummary"];
export type BookDetail = Schemas["BookDetail"];
export type BookStatus = Schemas["BookStatus"];
export type ExtractionWarning = Schemas["ExtractionWarning"];
export type CurriculumListResponse = Schemas["CurriculumListResponse"];
export type CurriculumVersionSummary = Schemas["CurriculumVersionSummary"];
export type CurriculumVersionDetail = Schemas["CurriculumVersionDetail"];
export type CurriculumVersionUsage = Schemas["CurriculumVersionUsage"];
export type TaxonomyDocumentGuide = Schemas["TaxonomyDocumentGuide"];
export type TreeUpdate = Schemas["TreeUpdate"];
export type TopicOut = Schemas["TopicOut"];
export type SubtopicSummary = Schemas["SubtopicSummary"];
export type SubtopicDetail = Schemas["SubtopicDetail"];
export type SubtopicEvidence = Schemas["SubtopicEvidenceOut"];
export type ProposalWarning = Schemas["DisplayProposalWarning"];
export type ExtractionMetadata = Schemas["DisplayExtractionMetadata"];
export type BatchRunListResponse = Schemas["BatchRunListResponse"];
export type TypeInstructionListResponse = Schemas["TypeInstructionListResponse"];
export type TypeInstruction = Schemas["TypeInstructionOut"];
export type Guideline = Schemas["GuidelineOut"];
export type GuidelineListResponse = Schemas["GuidelineListResponse"];
export type JudgeMetricId = Schemas["JudgeMetricId"];
export type JudgePromptListResponse = Schemas["JudgePromptListResponse"];
export type JudgePrompt = Schemas["JudgePromptOut"];
export type JudgeStats = Schemas["JudgeStatsResponse"];
export type JudgeStat = Schemas["JudgeStatsOut"];
export type StyleTrust = Schemas["StyleTrustOut"];
export type JudgeScorecard = Schemas["JudgeScorecardOut"];
export type JudgeScorecardResponse = Schemas["JudgeScorecardResponse"];

// Question setup, rounds and custom judges (docs/QUESTION_SETUP_PLAN.md).
export type QuestionStyle = Schemas["QuestionStyle"];
export type ExampleQuestion = Schemas["ExampleQuestion"];
export type StyleListResponse = Schemas["StyleListResponse"];
export type SetupSuggestion = Schemas["SetupSuggestion"];
export type SubtopicStyleSuggestion = Schemas["SubtopicStyleSuggestion"];
export type CellTarget = Schemas["CellTarget"];
export type SubtopicStyles = Schemas["SubtopicStyles"];
export type SaveSetupRequest = Schemas["SaveSetupRequest"];
export type SaveSetupResponse = Schemas["SaveSetupResponse"];
export type QuestionSetup = Schemas["QuestionSetupOut"];
export type CurrentSetupResponse = Schemas["CurrentSetupResponse"];
export type GenerationRound = Schemas["GenerationRoundOut"];
export type RoundStatus = Schemas["RoundStatus"];
export type CustomJudge = Schemas["CustomJudgeOut"];
export type CustomJudgeKind = Schemas["CustomJudgeKind"];
export type CustomJudgeResult = Schemas["CustomJudgeResult"];
export type CreateCustomJudgeRequest = Schemas["CreateCustomJudgeRequest"];
export type UpdateCustomJudgeRequest = Schemas["UpdateCustomJudgeRequest"];
export type ReviewRequest = Schemas["ReviewRequest"];
