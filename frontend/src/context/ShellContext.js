import { createContext, useContext, useState } from "react";

const ShellContext = createContext(null);

export function ShellProvider({ children }) {
  const [cartOpen, setCartOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatPrefill, setChatPrefill] = useState("");
  const [dishId, setDishId] = useState(null);
  const [checkoutOpen, setCheckoutOpen] = useState(false);

  const askAI = (text = "") => {
    setChatPrefill(text);
    setChatOpen(true);
  };

  return (
    <ShellContext.Provider
      value={{ cartOpen, setCartOpen, chatOpen, setChatOpen, chatPrefill, setChatPrefill, askAI, dishId, setDishId,
        checkoutOpen, setCheckoutOpen }}
    >
      {children}
    </ShellContext.Provider>
  );
}

export const useShell = () => useContext(ShellContext);
