import type { Metadata } from "next";

import { monthRange, parseMonth } from "@/components/classes/calendar-utils";
import { ClassCalendar } from "@/components/classes/class-calendar";
import { ClassList } from "@/components/classes/class-list";
import { PageHeader } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { LinkTabs } from "@/components/ui/tabs";
import { serverApi } from "@/lib/api/server";
import type { Page } from "@/types/api";
import type { ClassSummary } from "@/types/classes";

export const metadata: Metadata = { title: "My classes" };

const VIEWS = [
  { value: "today", label: "Today" },
  { value: "upcoming", label: "Upcoming" },
  { value: "past", label: "Past" },
  { value: "calendar", label: "Calendar" },
];

type Props = { searchParams: Promise<Record<string, string | string[] | undefined>> };

export default async function StudentClassesPage({ searchParams }: Props) {
  const raw = await searchParams;
  const view = VIEWS.some((v) => v.value === raw.view) ? String(raw.view) : "upcoming";
  const page = Math.max(1, Number(raw.page) || 1);
  return (
    <>
      <PageHeader title="My classes" description="Join opens 10 minutes before each class and stays open until it ends." />
      <LinkTabs basePath="/student/classes" current={view} options={VIEWS} param="view" />
      {view === "calendar" ? <CalendarView month={parseMonth(raw.month)} /> : <ListView view={view} page={page} />}
    </>
  );
}

async function CalendarView({ month }: { month: string }) {
  const { start, end } = monthRange(month);
  const classes = await serverApi<ClassSummary[]>(`/classes/calendar?start=${start}&end=${end}`);
  return <ClassCalendar month={month} classes={classes} basePath="/student/classes" linkBase="/student/classes" />;
}

async function ListView({ view, page }: { view: string; page: number }) {
  const classes = await serverApi<Page<ClassSummary>>(`/classes?view=${view}&page=${page}&page_size=20`);
  const empty = view === "today" ? "No classes today" : view === "past" ? "No past classes" : "No upcoming classes";
  return (
    <>
      <ClassList classes={classes.items} viewer="student" linkBase="/student/classes" emptyTitle={empty} />
      <Pagination page={page} pageSize={20} total={classes.total} basePath="/student/classes" params={{ view }} />
    </>
  );
}
