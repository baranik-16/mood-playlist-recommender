import Link from "next/link";

export function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2.5 font-semibold tracking-[-0.03em]">
      <span className="grid h-9 w-9 place-items-center rounded-full bg-[#171713] text-sm text-white">M</span>
      <span>Mood Playlist</span>
    </Link>
  );
}
