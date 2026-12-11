"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { Alert } from "@/components/ui/alert";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { api, errorMessage } from "@/lib/api/client";
import { formatDate } from "@/lib/format";
import type { User } from "@/types/api";

export function StudentTable({ students }: { students: User[] }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  async function setBlocked(student: User, block: boolean) {
    if (block && !window.confirm(`Block ${student.name}? They will not be able to log in.`)) return;
    setBusyId(student.id);
    setError(null);
    try {
      await api(`/admin/students/${student.id}/${block ? "block" : "unblock"}`, { method: "POST" });
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusyId(null);
    }
  }

  if (students.length === 0) return <EmptyState title="No students found" />;

  return (
    <div className="space-y-3">
      {error && <Alert>{error}</Alert>}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50/70 text-[0.8125rem] text-slate-600">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Email</th>
              <th className="px-4 py-3">Phone</th>
              <th className="px-4 py-3">Joined</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {students.map((student) => (
              <tr key={student.id}>
                <td className="px-4 py-3 font-medium">{student.name}</td>
                <td className="px-4 py-3">{student.email}</td>
                <td className="px-4 py-3">{student.phone}</td>
                <td className="px-4 py-3">{formatDate(student.created_at)}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={student.is_active ? "active" : "blocked"} />
                </td>
                <td className="px-4 py-3 text-right">
                  <Button
                    variant={student.is_active ? "secondary" : "primary"}
                    disabled={busyId === student.id}
                    onClick={() => setBlocked(student, student.is_active)}
                  >
                    {student.is_active ? "Block" : "Unblock"}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
