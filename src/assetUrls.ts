export function objectUrlFromFile(file: File | null): string | null {
  if (!file) return null;
  return URL.createObjectURL(file);
}
