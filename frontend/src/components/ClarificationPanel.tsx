import React, { useState } from "react";
import { MessageSquareWarning, Send } from "lucide-react";
import type { ClarificationQuestion } from "../types/hirelytics";

interface ClarificationPanelProps {
  threadId: string;
  questions: ClarificationQuestion[];
  isSubmitting: boolean;
  onSubmitAnswers: (answers: Record<string, string>) => Promise<void>;
}

export const ClarificationPanel: React.FC<ClarificationPanelProps> = ({
  threadId,
  questions,
  isSubmitting,
  onSubmitAnswers,
}) => {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [otherInputs, setOtherInputs] = useState<Record<string, string>>({});
  const [validationError, setValidationError] = useState<string | null>(null);

  const handleSelect = (qid: string, value: string) => {
    setAnswers((prev) => ({ ...prev, [qid]: value }));
    setValidationError(null);
  };

  const handleOtherChange = (qid: string, text: string) => {
    setOtherInputs((prev) => ({ ...prev, [qid]: text }));
    setValidationError(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const resolved: Record<string, string> = {};

    for (const q of questions) {
      const selected = (answers[q.id] || "").trim();
      const finalVal =
        selected === "Other" ? (otherInputs[q.id] || "").trim() : selected;

      if (q.required && !finalVal) {
        setValidationError(`Please answer: "${q.question}"`);
        return;
      }
      if (finalVal) {
        resolved[q.id] = finalVal;
      }
    }

    await onSubmitAnswers(resolved);
  };

  return (
    <div className="rounded-xl border border-indigo-200 bg-white p-6 shadow-sm">
      <div className="flex items-start gap-3 border-b border-slate-100 pb-4">
        <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
          <MessageSquareWarning className="h-5 w-5" />
        </div>
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            Clarification Required to Resume Research
          </h3>
          <p className="mt-1 text-sm text-slate-600">
            The agent paused via <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">interrupt()</code>{" "}
            because your request needs more specificity. Submitting will resume thread{" "}
            <span className="font-mono text-xs text-slate-500">{threadId.slice(0, 8)}...</span> without restarting.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="mt-5 space-y-6">
        {questions.map((q, idx) => {
          const selected = answers[q.id] || "";
          const showRadio = q.input_type === "radio" && q.options.length > 0;

          return (
            <div key={q.id} className="space-y-2.5">
              <label className="block text-sm font-semibold text-slate-800">
                {idx + 1}. {q.question}
                {q.required && <span className="ml-1 text-rose-500">*</span>}
              </label>

              {showRadio ? (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {q.options.map((opt) => {
                    const checked = selected === opt;
                    return (
                      <label
                        key={opt}
                        className={`flex cursor-pointer items-center gap-2.5 rounded-lg border px-3.5 py-2.5 text-sm transition-colors ${
                          checked
                            ? "border-indigo-600 bg-indigo-50 text-indigo-950 font-medium"
                            : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                        }`}
                      >
                        <input
                          type="radio"
                          name={q.id}
                          value={opt}
                          checked={checked}
                          onChange={() => handleSelect(q.id, opt)}
                          className="h-4 w-4 text-indigo-600 focus:ring-indigo-500"
                        />
                        <span>{opt}</span>
                      </label>
                    );
                  })}
                </div>
              ) : (
                <input
                  type="text"
                  value={selected}
                  onChange={(e) => handleSelect(q.id, e.target.value)}
                  placeholder="Enter your answer..."
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              )}

              {showRadio && selected === "Other" && (
                <input
                  type="text"
                  value={otherInputs[q.id] || ""}
                  onChange={(e) => handleOtherChange(q.id, e.target.value)}
                  placeholder={`Specify ${q.field}...`}
                  className="mt-2 w-full rounded-lg border border-indigo-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              )}
            </div>
          );
        })}

        {validationError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-sm text-rose-700">
            {validationError}
          </div>
        )}

        <div className="flex justify-end pt-2">
          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60"
          >
            <Send className="h-4 w-4" />
            {isSubmitting ? "Resuming Thread..." : "Submit & Resume Analysis"}
          </button>
        </div>
      </form>
    </div>
  );
};
