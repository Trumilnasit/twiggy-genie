import { useEffect, useState } from "react";

/** Seconds left until `expiresAt`; calls `onExpire` once when it reaches zero. */
export function useCountdown(expiresAt: string | undefined, onExpire: () => void): number {
  const left = () => (expiresAt ? Math.max(0, Math.round((new Date(expiresAt).getTime() - Date.now()) / 1000)) : 0);
  const [seconds, setSeconds] = useState(left);
  useEffect(() => {
    if (!expiresAt) return;
    setSeconds(left());
    const id = setInterval(() => {
      const s = left();
      setSeconds(s);
      if (s === 0) { clearInterval(id); onExpire(); }
    }, 1000);
    return () => clearInterval(id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [expiresAt]);
  return seconds;
}

export const formatClock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
