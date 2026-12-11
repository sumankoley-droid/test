"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/alert";
import { Button, buttonClass } from "@/components/ui/button";
import { Card, EmptyState } from "@/components/ui/card";
import { Field, Input, Select } from "@/components/ui/field";
import { api, errorMessage } from "@/lib/api/client";
import {
  CERTIFICATE_TYPE_LABEL,
  type CertificateTemplate,
  type CertificateType,
  type TemplateFont,
  type TemplateImageKind,
} from "@/types/certificates";

const BASE = "/admin/certificate-templates";
const IMAGE_LABEL: Record<TemplateImageKind, string> = {
  logo: "Logo",
  signature: "Authorised signature",
  background: "Background (full page, landscape)",
};

export function TemplateManager({ templates }: { templates: CertificateTemplate[] }) {
  const [editing, setEditing] = useState<CertificateTemplate | "new" | null>(null);

  return (
    <div className="space-y-4">
      {editing ? (
        <TemplateForm template={editing === "new" ? null : editing} onDone={() => setEditing(null)} />
      ) : (
        <Button onClick={() => setEditing("new")}>New template</Button>
      )}
      {templates.length === 0 ? (
        <EmptyState title="No templates yet">
          Certificates use the built-in design until you add one. Each certificate type uses its active template.
        </EmptyState>
      ) : (
        <ul className="grid gap-4 lg:grid-cols-2">
          {templates.map((template) => (
            <li key={template.id}>
              <TemplateCard template={template} onEdit={() => setEditing(template)} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function TemplateCard({ template, onEdit }: { template: CertificateTemplate; onEdit: () => void }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [version, setVersion] = useState(0);

  async function uploadImage(kind: TemplateImageKind, file: File | undefined) {
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    setBusy(true);
    setError(null);
    try {
      await api(`${BASE}/${template.id}/images/${kind}`, { method: "PUT", body });
      setVersion((v) => v + 1);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function removeImage(kind: TemplateImageKind) {
    setBusy(true);
    try {
      await api(`${BASE}/${template.id}/images/${kind}`, { method: "DELETE" });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm(`Delete the template "${template.name}"? Certificates fall back to the built-in design.`)) return;
    setBusy(true);
    try {
      await api(`${BASE}/${template.id}`, { method: "DELETE" });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  const has: Record<TemplateImageKind, boolean> = {
    logo: template.has_logo,
    signature: template.has_signature,
    background: template.has_background,
  };

  return (
    <Card className="space-y-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {CERTIFICATE_TYPE_LABEL[template.type]}
          </p>
          <h3 className="font-semibold">{template.name}</h3>
          <p className="text-sm text-slate-600">{template.layout.title ?? "Default title"} · {template.layout.font}</p>
        </div>
        {template.is_active ? (
          <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800 ring-1 ring-emerald-200">
            Active
          </span>
        ) : (
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">Inactive</span>
        )}
      </div>

      <div className="flex gap-2" aria-label="Colours">
        {[template.layout.primary_color, template.layout.accent_color, template.layout.text_color].map((color, i) => (
          <span key={i} className="size-6 rounded-full border border-slate-200" style={{ background: color }} />
        ))}
      </div>

      {error && <Alert>{error}</Alert>}

      <div className="space-y-3">
        {(Object.keys(IMAGE_LABEL) as TemplateImageKind[]).map((kind) => (
          <div key={kind} className="flex flex-wrap items-center gap-3 text-sm">
            <span className="w-48 text-slate-700">{IMAGE_LABEL[kind]}</span>
            {has[kind] ? (
              <>
                {/* Private image served by an admin-only endpoint. */}
                <img
                  src={`/api/v1${BASE}/${template.id}/images/${kind}?v=${version}`}
                  alt={IMAGE_LABEL[kind]}
                  className="h-10 max-w-32 rounded border border-slate-200 bg-white object-contain"
                />
                <Button variant="ghost" disabled={busy} onClick={() => removeImage(kind)}>
                  Remove
                </Button>
              </>
            ) : (
              <span className="text-slate-500">None</span>
            )}
            <label className={buttonClass("secondary", "cursor-pointer")}>
              {has[kind] ? "Replace" : "Upload"}
              <input
                type="file"
                accept="image/png,image/jpeg"
                className="sr-only"
                disabled={busy}
                onChange={(e) => uploadImage(kind, e.target.files?.[0])}
              />
            </label>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap gap-2">
        <a href={`/api/v1${BASE}/${template.id}/preview`} target="_blank" rel="noreferrer" className={buttonClass("secondary")}>
          Preview PDF
        </a>
        <Button variant="ghost" onClick={onEdit} disabled={busy}>
          Edit
        </Button>
        <Button variant="danger" onClick={remove} disabled={busy} className="ml-auto">
          Delete
        </Button>
      </div>
    </Card>
  );
}

function TemplateForm({ template, onDone }: { template: CertificateTemplate | null; onDone: () => void }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const layout = template?.layout;

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim() || null;
    setBusy(true);
    setError(null);
    try {
      await api(template ? `${BASE}/${template.id}` : BASE, {
        method: template ? "PUT" : "POST",
        json: {
          type: form.get("type"),
          name: text("name"),
          is_active: form.get("is_active") === "on",
          layout: {
            title: text("title"),
            primary_color: form.get("primary_color"),
            accent_color: form.get("accent_color"),
            text_color: form.get("text_color"),
            font: form.get("font"),
            show_border: form.get("show_border") === "on",
            footer_text: text("footer_text"),
          },
        },
      });
      router.refresh();
      onDone();
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Card>
      <form onSubmit={onSubmit} className="space-y-4">
        <h2 className="font-semibold">{template ? "Edit template" : "New template"}</h2>
        {error && <Alert>{error}</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Certificate type">
            <Select name="type" defaultValue={template?.type ?? "course_completion"}>
              {(Object.keys(CERTIFICATE_TYPE_LABEL) as CertificateType[]).map((value) => (
                <option key={value} value={value}>
                  {CERTIFICATE_TYPE_LABEL[value]}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Template name">
            <Input name="name" required minLength={2} maxLength={120} defaultValue={template?.name ?? ""} />
          </Field>
          <Field label="Title on the certificate" hint="Empty: e.g. Certificate of Completion">
            <Input name="title" maxLength={80} defaultValue={layout?.title ?? ""} />
          </Field>
          <Field label="Font">
            <Select name="font" defaultValue={layout?.font ?? "Helvetica"}>
              {(["Helvetica", "Times-Roman", "Courier"] as TemplateFont[]).map((font) => (
                <option key={font} value={font}>
                  {font === "Times-Roman" ? "Times" : font}
                </option>
              ))}
            </Select>
          </Field>
          <div className="grid grid-cols-3 gap-3 sm:col-span-2">
            <Field label="Title and border">
              <Input name="primary_color" type="color" defaultValue={layout?.primary_color ?? "#1d45ad"} className="h-10 p-1" />
            </Field>
            <Field label="Student name">
              <Input name="accent_color" type="color" defaultValue={layout?.accent_color ?? "#b7791f"} className="h-10 p-1" />
            </Field>
            <Field label="Text">
              <Input name="text_color" type="color" defaultValue={layout?.text_color ?? "#1e293b"} className="h-10 p-1" />
            </Field>
          </div>
          <Field label="Footer text (optional)">
            <Input name="footer_text" maxLength={200} defaultValue={layout?.footer_text ?? ""} />
          </Field>
        </div>
        <div className="flex flex-wrap gap-6 text-sm">
          <label className="flex items-center gap-2">
            <input type="checkbox" name="show_border" defaultChecked={layout?.show_border ?? true} />
            Draw a border
          </label>
          <label className="flex items-center gap-2">
            <input type="checkbox" name="is_active" defaultChecked={template?.is_active ?? true} />
            Active (replaces the current template of this type)
          </label>
        </div>
        <div className="flex gap-2">
          <Button type="submit" disabled={busy}>
            Save template
          </Button>
          <Button variant="secondary" onClick={onDone} disabled={busy}>
            Cancel
          </Button>
        </div>
      </form>
    </Card>
  );
}
