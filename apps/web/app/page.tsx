import { AuthHome } from "@/src/features/auth/auth-home";
import { authErrorMessage } from "@/src/features/auth/auth-error";

export default async function Home({
  searchParams,
}: {
  searchParams: Promise<{ auth_error?: string | string[] }>;
}) {
  const { auth_error: error } = await searchParams;
  const search = new URLSearchParams();
  if (typeof error === "string") search.set("auth_error", error);
  return <AuthHome authError={authErrorMessage(search.toString())} />;
}
