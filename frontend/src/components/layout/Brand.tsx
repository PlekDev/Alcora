import Link from "next/link";

export function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2 rounded-lg" aria-label="Alcora, ir al inicio">
      <span
        aria-hidden
        className="grid size-8 place-items-center rounded-lg bg-accent text-[15px] font-semibold text-white"
      >
        A
      </span>
      <span className="text-[17px] font-semibold tracking-tight">Alcora</span>
    </Link>
  );
}
