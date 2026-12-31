import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { cn } from "@/src/lib/utils";

const buttonVariants = cva(
  "ui-button inline-flex items-center justify-center gap-2 rounded-md border border-solid px-4 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ui-accent disabled:cursor-not-allowed disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "border-transparent bg-ui-accent text-ui-accent-foreground",
        secondary: "border-ui-border bg-ui-muted text-ui-foreground",
        outline: "border-ui-border bg-ui-background text-ui-foreground",
        ghost: "border-transparent bg-transparent text-ui-foreground",
        destructive: "border-transparent bg-ui-danger text-white",
      },
      size: {
        default: "min-h-10",
        sm: "min-h-8 px-3",
        lg: "min-h-12 px-6",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

type ButtonProps = ComponentProps<"button"> & VariantProps<typeof buttonVariants> & (
  | { asChild: true; disabled?: false }
  | { asChild?: false; disabled?: boolean }
);

export function Button({ asChild = false, className, variant, size, type, disabled, ...props }: ButtonProps) {
  if (asChild && disabled) throw new Error("Disabled Button cannot use asChild");
  const Component = asChild ? Slot : "button";
  return (
    <Component
      className={cn(buttonVariants({ variant, size }), className)}
      type={asChild ? type : type ?? "button"}
      disabled={disabled}
      {...props}
    />
  );
}
