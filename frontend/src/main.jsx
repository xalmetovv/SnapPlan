import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter, Navigate, Route, Routes } from "react-router"
import { Toaster } from "sonner"
import { LoadError } from "@/components/items"
import { Shell } from "@/components/shell"
import { UploadProvider } from "@/components/upload"
import { useMe } from "@/lib/api"
import { AuthPage } from "@/pages/auth"
import { HomePage } from "@/pages/home"
import { InboxPage } from "@/pages/inbox"
import { LibraryPage } from "@/pages/library"
import { ReviewPage } from "@/pages/review"
import { SchedulePage } from "@/pages/schedule"
import { SettingsPage } from "@/pages/settings"
import "./index.css"

// When the session runs out in the middle of something, go back to the login page.
const onError = (error) => { if (error.status === 401) client.setQueryData(["me"], null) }
const client = new QueryClient({
  queryCache: new QueryCache({ onError }),
  mutationCache: new MutationCache({ onError }),
  defaultOptions: {
    queries: { staleTime: 5_000, retry: (count, error) => count < 2 && !(error.status >= 400 && error.status < 500) },
  },
})

function App() {
  const { data: me, isPending, error, refetch } = useMe()
  if (isPending) return null
  if (error) return <main className="mx-auto max-w-md p-6 pt-24"><LoadError error={error} retry={refetch} /></main>
  if (!me) return <AuthPage />
  return (
    <UploadProvider>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<HomePage />} />
          <Route path="review" element={<ReviewPage />} />
          <Route path="schedule" element={<SchedulePage />} />
          <Route path="inbox" element={<InboxPage />} />
          <Route path="library" element={<LibraryPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </UploadProvider>
  )
}

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <BrowserRouter>
        <App />
        <Toaster position="bottom-right" mobileOffset={{ bottom: 96 }} toastOptions={{
          classNames: { description: "text-muted-foreground!" },
          style: { background: "var(--popover)", color: "var(--popover-foreground)", borderColor: "var(--border)", fontFamily: "var(--font-sans)" },
          actionButtonStyle: { background: "var(--primary)", color: "var(--primary-foreground)" },
        }} />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)

if ("serviceWorker" in navigator && import.meta.env.PROD) navigator.serviceWorker.register("/sw.js").catch(() => {})
