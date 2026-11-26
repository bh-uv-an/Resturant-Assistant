import { createContext, useContext, useEffect, useState } from "react";
import { api, tokenStore } from "@/lib/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);

  useEffect(() => {
    let active = true;
    const handleLogout = () => {
      tokenStore.clear();
      setUser(undefined);
    };

    window.addEventListener("auth:logout", handleLogout);
    if (!tokenStore.get()) {
      setUser(undefined);
    } else {
      api.get("/auth/me")
        .then(({ data }) => {
          if (active) setUser(data);
        })
        .catch((error) => {
          if (error.response?.status !== 401) {
            console.error("Failed to restore the authentication session.", error);
          }
          if (active) setUser(undefined);
        });
    }

    return () => {
      active = false;
      window.removeEventListener("auth:logout", handleLogout);
    };
  }, []);

  const login = async (email, password) => {
    const { data } = await api.post("/auth/login", { email, password });
    tokenStore.set(data.access_token);
    setUser(data.user);
    return data.user;
  };

  const register = async (details) => {
    const { data } = await api.post("/auth/register", details);
    tokenStore.set(data.access_token);
    setUser(data.user);
    return data.user;
  };

  const logout = () => {
    tokenStore.clear();
    setUser(undefined);
  };

  const value = {
    user,
    login,
    register,
    logout,
    isStaff: user?.role === "admin" || user?.role === "staff",
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === null) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}