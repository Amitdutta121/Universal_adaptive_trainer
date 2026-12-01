import type { Route } from "next";
import Link from "next/link";
import { LogoGlyph } from "@/components/brand-logo";

export function StudentBrand({
  className = "",
  title = "Student Classroom",
  href = "/students/join",
  productName = true,
}: {
  className?: string;
  title?: string;
  href?: string;
  /** Off on the learning study: "Adaptive" would hint at a study condition to participants. */
  productName?: boolean;
}) {
  return (
    <header className={`student-shell__header ${className}`}>
      <Link href={href as Route} className="student-shell__brand">
        <span className="student-shell__brand-mark">
          <LogoGlyph className="size-5" />
        </span>
        <span>
          {productName ? <span className="student-shell__eyebrow">Adaptive Trainer</span> : null}
          <span className="student-shell__title">{title}</span>
        </span>
      </Link>
    </header>
  );
}
