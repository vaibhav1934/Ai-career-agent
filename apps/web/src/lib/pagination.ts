export const PAGE_SIZE = 50;

export async function nextPage<T extends { id: string }>(
  current: T[],
  load: (offset: number) => Promise<T[]>,
): Promise<{ changed: true } | { changed: false; items: T[]; more: boolean }> {
  const boundaryOffset = Math.max(0, current.length - PAGE_SIZE);
  const boundary = current.slice(boundaryOffset);
  const matches = (page: T[]) =>
    page.length >= boundary.length && boundary.every((item, index) => item.id === page[index].id);

  if (!matches(await load(boundaryOffset))) return { changed: true };
  const page = await load(current.length);
  if (!matches(await load(boundaryOffset))) return { changed: true };

  const ids = new Set(current.map((item) => item.id));
  if (page.some((item) => ids.has(item.id))) return { changed: true };
  return { changed: false, items: [...current, ...page], more: page.length === PAGE_SIZE };
}
