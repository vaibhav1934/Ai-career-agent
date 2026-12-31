import type { ComponentProps } from "react";
import { cn } from "@/src/lib/utils";

export function Skeleton({ className, ...props }: ComponentProps<"div">) {
  return <div aria-hidden="true" className={cn("ui-skeleton animate-pulse rounded-md bg-ui-muted", className)} {...props} />;
}
