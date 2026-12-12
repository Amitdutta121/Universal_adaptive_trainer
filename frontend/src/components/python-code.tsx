"use client";

import { python } from "@codemirror/lang-python";
import CodeMirror, { EditorView, keymap, Prec } from "@uiw/react-codemirror";
import { useMemo, useRef } from "react";

const BASE_THEME = EditorView.theme({
  // !important: the dark theme sets its own background; the container's colour wins.
  "&": { fontSize: "13px", backgroundColor: "transparent !important" },
  "&.cm-focused": { outline: "none" },
  ".cm-scroller": {
    fontFamily: "var(--font-mono, ui-monospace, SFMono-Regular, Menlo, Consolas, monospace)",
    lineHeight: "1.5rem",
  },
  ".cm-content": { padding: "12px 0" },
  ".cm-gutters": { backgroundColor: "transparent !important", border: "none" },
});

/** Python, highlighted, read-only: the code a question gives the student to read. */
export function PythonCodeView({ code, python: highlight = true }: { code: string; python?: boolean }) {
  return (
    <CodeMirror
      value={code}
      theme="dark"
      editable={false}
      readOnly
      basicSetup={{
        lineNumbers: false,
        foldGutter: false,
        highlightActiveLine: false,
        highlightActiveLineGutter: false,
      }}
      extensions={[...(highlight ? [python()] : []), BASE_THEME, EditorView.theme({ ".cm-content": { padding: "16px" } })]}
    />
  );
}

/**
 * The Python answer editor: highlighting, line numbers, Tab to indent, bracket matching.
 * Mod-Enter submits instead of inserting a line, as the plain answer box did.
 */
export function PythonCodeEditor({
  value,
  onChange,
  onSubmit,
  labelledBy,
  placeholder,
  python: highlight = true,
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit?: () => void;
  labelledBy: string;
  placeholder?: string;
  /** False for a non-Python language: the editor stays, without Python highlighting. */
  python?: boolean;
}) {
  // A ref, so a new onSubmit each render does not rebuild the editor's extensions.
  const submit = useRef(onSubmit);
  submit.current = onSubmit;
  const extensions = useMemo(
    () => [
      ...(highlight ? [python()] : []),
      BASE_THEME,
      EditorView.contentAttributes.of({ "aria-labelledby": labelledBy }),
      Prec.highest(
        keymap.of([
          {
            key: "Mod-Enter",
            run: () => {
              submit.current?.();
              return true;
            },
          },
        ]),
      ),
    ],
    [labelledBy, highlight],
  );
  return (
    <CodeMirror
      value={value}
      onChange={onChange}
      theme="dark"
      extensions={extensions}
      placeholder={placeholder}
      minHeight="12rem"
      maxHeight="32rem"
      basicSetup={{ autocompletion: false, highlightActiveLine: false }}
    />
  );
}
