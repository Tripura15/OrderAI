import React from "react";
import { Check, Zap } from "lucide-react";

const STEPS = [
  { id: 1, label: "Input Received" },
  { id: 2, label: "AI Processing" },
  { id: 3, label: "Validation" },
  { id: 4, label: "Review & Edit" },
  { id: 5, label: "Confirm Order" },
];

export default function WorkflowStepper({ currentStep = 0 }) {
  return (
    <div className="bg-white rounded-2xl px-5 py-4 shadow-card border border-slate-100">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2 text-sm font-bold text-navy-800">
          <Zap className="w-4 h-4 text-brand-500 fill-brand-500" />
          <span>Order Intake Workflow</span>
        </div>
        <span className="text-xs text-slate-400 font-medium">
          {currentStep > 0
            ? `Step ${currentStep} of 5`
            : "Awaiting order input"}
        </span>
      </div>

      <div className="grid grid-cols-5 gap-2 items-center">
        {STEPS.map((step, idx) => {
          const isCompleted = currentStep > step.id;
          const isActive = currentStep === step.id;
          return (
            <div key={step.id} className="relative flex flex-col items-center">
              {idx < STEPS.length - 1 && (
                <div
                  className={`hidden sm:block absolute top-4 left-1/2 w-full h-0.5 ${
                    currentStep > step.id ? "bg-brand-500" : "bg-slate-200"
                  }`}
                />
              )}
              <div
                className={`relative z-10 w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold border-2 transition-colors ${
                  isCompleted
                    ? "bg-emerald-500 border-emerald-500 text-white"
                    : isActive
                    ? "bg-brand-500 border-brand-500 text-white shadow-sm"
                    : "bg-slate-100 border-slate-200 text-slate-500"
                }`}
              >
                {isCompleted ? <Check className="w-4 h-4" /> : step.id}
              </div>
              <span
                className={`mt-1.5 text-[11px] sm:text-xs text-center font-medium ${
                  isActive
                    ? "text-navy-900 font-semibold"
                    : isCompleted
                    ? "text-emerald-700"
                    : "text-slate-500"
                }`}
              >
                {step.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
