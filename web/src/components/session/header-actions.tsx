"use client";

import Link from "next/link";

import { useSession } from "@/components/session/session-provider";

const icon = "relative inline-flex size-11 items-center justify-center";

function Count({ value }: { value: number }) {
  if (!value) return null;
  return (
    <span className="absolute top-1.5 right-0.5 min-w-4 rounded-full bg-ink px-1 text-center text-[10px] leading-4 font-semibold text-white">
      {value}
    </span>
  );
}

export function HeaderActions() {
  const { locale, dict, user, cartCount, wishlist, openAuth } = useSession();
  return (
    <div className="flex items-center">
      <Link href={`/${locale}/wishlist`} aria-label={`${dict.wishlist.title}: ${wishlist.size}`} className={icon}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
          <path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" />
        </svg>
        <Count value={wishlist.size} />
      </Link>
      {user ? (
        <Link href={`/${locale}/account`} aria-label={dict.auth.account} className={icon}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <circle cx="12" cy="8" r="4" />
            <path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7z" />
          </svg>
        </Link>
      ) : (
        <button type="button" onClick={() => openAuth("login")} aria-label={dict.auth.login} className={icon}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
            <circle cx="12" cy="8" r="4" />
            <path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7" />
          </svg>
        </button>
      )}
      <Link href={`/${locale}/cart`} aria-label={`${dict.cart.title}: ${cartCount}`} className={icon}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
          <path d="M5 8h14l-1 12H6L5 8z" />
          <path d="M9 8V6a3 3 0 0 1 6 0v2" />
        </svg>
        <Count value={cartCount} />
      </Link>
    </div>
  );
}
