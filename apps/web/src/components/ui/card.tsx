import type { ComponentProps } from "react";
import { cn } from "@/src/lib/utils";

export function Card({ className, ...props }: ComponentProps<"div">) {
  return <div className={cn("ui-card rounded-lg border border-solid border-ui-border bg-ui-background p-4 text-ui-foreground", className)} {...props} />;
}
