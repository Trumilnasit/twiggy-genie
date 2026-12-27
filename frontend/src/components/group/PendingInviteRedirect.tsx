import { useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { needsOnboarding, useAuth } from "../../auth/AuthContext";
import { pendingInvite } from "./api";

/** After sign-up and onboarding, sends a friend back to the invite they opened. Renders nothing. */
export default function PendingInviteRedirect() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    const code = pendingInvite.get();
    if (!code || !user || needsOnboarding(user) || pathname.startsWith("/join/")) return;
    navigate(`/join/${code}`, { replace: true });
  }, [user, pathname, navigate]);

  return null;
}
