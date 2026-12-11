import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

const CONTROL =
  "block w-full rounded-md border border-slate-300 bg-white px-3 text-sm text-slate-900 " +
  "shadow-[inset_0_1px_1px_rgb(15_23_42/0.04)] placeholder:text-slate-400 " +
  "transition-[border-color,box-shadow] duration-150 " +
  "hover:border-slate-400 focus:border-brand-600 focus:outline-none focus:ring-[3px] focus:ring-brand-600/15 " +
  "disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-500";

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block space-y-1.5">
      <span className="block text-sm font-medium text-slate-800">{label}</span>
      {children}
      {hint && <span className="block text-xs leading-5 text-slate-500">{hint}</span>}
    </label>
  );
}

export function Input({ className = "", ...props }: InputHTMLAttributes<HTMLInputElement>) {
  const sizing = props.type === "file" ? "py-1.5 file:mr-3 file:rounded file:border-0 file:bg-brand-50 file:px-3 file:py-1 file:text-sm file:font-medium file:text-brand-700" : "h-10";
  return <input {...props} className={`${CONTROL} ${sizing} ${className}`} />;
}

export function Select({ className = "", ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={`${CONTROL} h-10 pr-8 ${className}`} />;
}

export function Textarea({ className = "", ...props }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea rows={3} {...props} className={`${CONTROL} py-2 leading-6 ${className}`} />;
}
