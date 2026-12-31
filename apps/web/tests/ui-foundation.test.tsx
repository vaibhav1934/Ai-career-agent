import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Alert } from "@/src/components/ui/alert";
import { Badge } from "@/src/components/ui/badge";
import { Button } from "@/src/components/ui/button";
import { Card } from "@/src/components/ui/card";
import { Input } from "@/src/components/ui/input";
import { Skeleton } from "@/src/components/ui/skeleton";
import { cn } from "@/src/lib/utils";

describe("UI primitives", () => {
  it("renders button variants, disables native buttons and preserves child links", () => {
    render(
      <>
        <Button variant="outline" size="sm" disabled>Save</Button>
        <Button asChild><a href="/profile">Profile</a></Button>
      </>,
    );
    const disabled = screen.getByRole("button", { name: "Save" });
    expect(disabled).toBeDisabled();
    expect(disabled).toHaveAttribute("type", "button");
    expect(disabled).toHaveClass("border-ui-border", "min-h-8");
    const link = screen.getByRole("link", { name: "Profile" });
    expect(link).toHaveAttribute("href", "/profile");
    expect(link).toHaveClass("ui-button");
  });

  it("keeps labels, alerts, decorative skeletons and card content accessible", () => {
    const { container } = render(
      <Card>
        <label htmlFor="job-filter">Filter</label>
        <Input id="job-filter" disabled />
        <Badge variant="secondary">Stale</Badge>
        <Alert>Could not load jobs.</Alert>
        <Skeleton data-testid="skeleton" />
      </Card>,
    );
    expect(screen.getByLabelText("Filter")).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("Could not load jobs.");
    expect(screen.getByText("Stale")).toHaveClass("bg-ui-muted");
    expect(screen.getByTestId("skeleton")).toHaveAttribute("aria-hidden", "true");
    expect(container.firstElementChild).toHaveClass("border-solid");
  });

  it("merges conditional and conflicting utility classes", () => {
    expect(cn("p-2", false && "hidden", "p-4")).toBe("p-4");
  });
});
