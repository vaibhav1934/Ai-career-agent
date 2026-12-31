import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/src/lib/utils";

const badgeVariants = cva("ui-badge inline-flex items-center rounded-full border border-solid px-2 py-0.5 text-xs font-medium", {
  variants: {
    variant: {
      default: "border-transparent bg-ui-accent text-ui-accent-foreground",
      secondary: "border-ui-border bg-ui-muted text-ui-foreground",
      outline: "border-ui-border bg-ui-background text-ui-foreground",
    },
  },
  defaultVariants: { variant: "default" },
});

export function Badge({ className, variant, ...props }: ComponentProps<"span"> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
