export function ErrorAlert({ message }: { message: string | null }) {
  return message ? <p role="alert">{message}</p> : null;
}
