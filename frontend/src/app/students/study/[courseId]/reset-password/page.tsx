import type { Metadata } from "next";
import { StudyResetScreen } from "../../study-screen";

export const metadata: Metadata = { title: "Choose a new password · Learning Study" };

/** The link in the study's password-reset email (`app/auth/email.py`). */
export default async function StudyResetPasswordPage({
  params,
  searchParams,
}: PageProps<"/students/study/[courseId]/reset-password">) {
  const { courseId } = await params;
  const { token } = await searchParams;
  return (
    <StudyResetScreen courseId={Number(courseId)} token={typeof token === "string" ? token : ""} />
  );
}
