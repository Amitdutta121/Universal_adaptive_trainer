import type { Metadata } from "next";
import { StudentHome } from "./student-home";

export const metadata: Metadata = { title: "Learning Study" };

export default function StudentHomePage() {
  return <StudentHome />;
}
