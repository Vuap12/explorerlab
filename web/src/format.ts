export function shortHash(value: string | null | undefined, head = 10, tail = 8): string {
  if (!value) return "—";
  if (value.length <= head + tail + 1) return value;
  return `${value.slice(0, head)}…${value.slice(-tail)}`;
}

export function formatTime(unix: number | null | undefined): string {
  if (!unix) return "—";
  const date = new Date(unix * 1000);
  if (Number.isNaN(date.getTime())) return "—";
  const iso = date.toISOString().replace("T", " ").replace(".000Z", " UTC");
  return iso;
}

export function ago(unix: number | null | undefined): string {
  if (!unix) return "";
  const seconds = Math.max(0, Math.floor(Date.now() / 1000 - unix));
  if (seconds < 60) return `${seconds}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

/** Group an integer string into thousands without turning it into a float. */
export function groupDigits(value: string | number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const text = String(value);
  const negative = text.startsWith("-");
  const body = negative ? text.slice(1) : text;
  const [whole, fraction] = body.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return `${negative ? "-" : ""}${grouped}${fraction ? "." + fraction : ""}`;
}

export function amountText(amount: { formatted: string; symbol: string } | null | undefined): string {
  if (!amount) return "—";
  return `${groupDigits(amount.formatted)} ${amount.symbol}`;
}

export function numberText(value: number | string | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return groupDigits(value);
}

export function bytesText(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KiB`;
  return `${(value / (1024 * 1024)).toFixed(2)} MiB`;
}
