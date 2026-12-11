"use client";

import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";

export function LogoutButton() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  return (
    <Button
      variant="ghost"
      disabled={pending}
      aria-label="Log out"
      className="px-2.5"
      onClick={() =>
        startTransition(async () => {
          await api("/auth/logout", { method: "POST" });
          router.push("/login");
          router.refresh();
        })
      }
    >
      <LogOut className="size-[1.125rem]" aria-hidden="true" />
      <span className="hidden lg:inline">Log out</span>
    </Button>
  );
}
