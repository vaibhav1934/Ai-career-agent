import type { ComponentProps } from "react";
import { cn } from "@/src/lib/utils";

export function Alert({ className, ...props }: ComponentProps<"div">) {
  return <div role="alert" className={cn("ui-alert rounded-md border border-solid border-ui-border bg-ui-background p-4 text-ui-foreground", className)} {...props} />;
}
