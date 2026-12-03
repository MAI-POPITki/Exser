import { Outlet } from "react-router-dom";
import { Footer } from "../components/Footer";
import { Header } from "../components/Header";
import { HelpAssistant } from "../components/HelpAssistant";

import { FavoritesProvider } from "../context/FavoritesContext";

export function MainLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <FavoritesProvider>
        <Header />
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">
          <Outlet />
        </main>
        <Footer />
        <HelpAssistant />
      </FavoritesProvider>
    </div>
  );
}
