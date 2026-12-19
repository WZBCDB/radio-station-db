// Photos are hosted externally (e.g. Cloudflare R2) and referenced by filename only.
const PHOTO_BASE_URL = process.env.NEXT_PUBLIC_PHOTO_BASE_URL ?? "";
const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";

export function getPhotoUrl(filename: string | null | undefined): string | null {
  return getPhotoUrls(filename)[0] ?? null;
}

export function getPhotoUrls(filename: string | null | undefined): string[] {
  if (!filename) return [];

  const paths = [filename];
  const alternatePath = swapJpgJpeg(filename);
  if (alternatePath) paths.push(alternatePath);

  const bases = [
    PHOTO_BASE_URL ? PHOTO_BASE_URL.replace(/\/$/, "") : "",
    SUPABASE_URL
      ? `${SUPABASE_URL.replace(/\/$/, "")}/storage/v1/object/public/media-photos`
      : "",
  ].filter(Boolean);

  return bases.flatMap((base) =>
    paths.map((path) => `${base}/${encodeStoragePath(path)}`)
  );
}

function encodeStoragePath(path: string): string {
  return path
    .replace(/^\/+/, "")
    .split("/")
    .filter(Boolean)
    .map(encodeURIComponent)
    .join("/");
}

export function loadNextPhotoUrl(image: HTMLImageElement, urls: string[]): boolean {
  const currentIndex = Number(image.dataset.photoUrlIndex ?? 0);
  const nextUrl = urls[currentIndex + 1];
  if (!nextUrl) return false;

  image.dataset.photoUrlIndex = String(currentIndex + 1);
  image.src = nextUrl;
  return true;
}

// Source spreadsheets aren't consistent about .jpg vs .jpeg for the same photo;
// swap the extension so callers can retry the alternate spelling on load failure.
export function swapJpgJpeg(path: string): string | null {
  if (/\.jpeg$/i.test(path)) return path.replace(/\.jpeg$/i, ".jpg");
  if (/\.jpg$/i.test(path)) return path.replace(/\.jpg$/i, ".jpeg");
  return null;
}
