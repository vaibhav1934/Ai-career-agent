import type { ComponentProps } from "react";
import { cn } from "@/src/lib/utils";

export function Input({ className, ...props }: ComponentProps<"input">) {
  return <input className={cn("ui-input w-full rounded-md border border-solid border-ui-border bg-ui-background px-3 py-2 text-ui-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ui-accent disabled:cursor-not-allowed disabled:opacity-50", className)} {...props} />;
}
