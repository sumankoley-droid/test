import type { Metadata } from "next";
import Link from "next/link";

import { monthRange, parseMonth } from "@/components/classes/calendar-utils";
import { ClassCalendar } from "@/components/classes/class-calendar";
import { ClassList } from "@/components/classes/class-list";
import { buttonClass } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { ClassSummary } from "@/types/classes";

export const metadata: Metadata = { title: "Classes" };

const VIEWS = [
  { value: "upcoming", label: "Upcoming" },
  { value: "today", label: "Today" },
  { value: "past", label: "Past" },
  { value: "calendar", label: "Calendar" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function TeacherClassesPage({ searchParams }: Props) {
  const raw = await searchParams;
  const view = VIEWS.some((v) => v.value === raw.view) ? String(raw.view) : "upcoming";
  const page = Math.max(1, Number(raw.page) || 1);

  return (
    <>
      <PageHeader
        title="Classes"
        description="Live classes on Google Meet or Zoom for your students."
        actions={
          <Link href="/teacher/classes/new" className={buttonClass("primary")}>
            Schedule a class
          </Link>
        }
      />
      <LinkTabs basePath="/teacher/classes" current={view} options={VIEWS} param="view" />
      {view === "calendar" ? (
        <CalendarView month={parseMonth(raw.month)} />
      ) : (
        <ListView view={view} page={page} />
      )}
    </>
  );
}

async function CalendarView({ month }: { month: string }) {
  const { start, end } = monthRange(month);
  const classes = await serverApi<ClassSummary[]>(`/classes/calendar?start=${start}&end=${end}`);
  return <ClassCalendar month={month} classes={classes} basePath="/teacher/classes" linkBase="/teacher/classes" />;
}

async function ListView({ view, page }: { view: string; page: number }) {
  const classes = await serverApi<Page<ClassSummary>>(`/classes?view=${view}&page=${page}&page_size=20`);
  return (
    <>
      <ClassList classes={classes.items} viewer="teacher" linkBase="/teacher/classes" />
      <Pagination page={page} pageSize={20} total={classes.total} basePath="/teacher/classes" params={{ view }} />
    </>
  );
}
