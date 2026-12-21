import React from "react";
import { Navigate } from "react-router-dom";
import { useAppStore } from "@/stores/appStore";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, authChecked } = useAppStore();
  if (!authChecked) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-muted">
        Loading your Twiggy session...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}
