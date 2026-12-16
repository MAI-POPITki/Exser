import { Deals } from "./pages/Deals";
import { SmartDay,FreeSlot,Together,Teams } from "./pages/Planning";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { MainLayout } from "./layouts/MainLayout";
import { AvailabilityPage } from "./pages/AvailabilityPage";
import { FavoritesPage } from "./pages/FavoritesPage";
import { CompanyProfilePage } from "./pages/CompanyProfilePage";
import { DisputePage } from "./pages/DisputePage";
import { DisputeQueuePage } from "./pages/DisputeQueuePage";
import { DashboardPage } from "./pages/DashboardPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { ModeratorActivationPage } from "./pages/ModeratorActivationPage";
import { MessagesPage } from "./pages/MessagesPage";
import { NewServicePage } from "./pages/NewServicePage";
import { NewTaskPage } from "./pages/NewTaskPage";
import { RegisterPage } from "./pages/RegisterPage";
import { ServiceDetailPage } from "./pages/ServiceDetailPage";
import { ServicesPage } from "./pages/ServicesPage";
import { TaskDetailPage } from "./pages/TaskDetailPage";
import { TasksPage } from "./pages/TasksPage";
import { UserProfilePage } from "./pages/UserProfilePage";

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/deals" element={<ProtectedRoute><Deals /></ProtectedRoute>} />
            <Route path="/smartday" element={<ProtectedRoute><SmartDay /></ProtectedRoute>} />
            <Route path="/freeslot" element={<FreeSlot />} />
            <Route path="/together" element={<ProtectedRoute><Together /></ProtectedRoute>} />
            <Route path="/team" element={<ProtectedRoute><Teams /></ProtectedRoute>} />
            <Route path="/" element={<HomePage />} />
            <Route path="/services" element={<ServicesPage />} />
            <Route
              path="/services/new"
              element={
                <ProtectedRoute>
                  <NewServicePage />
                </ProtectedRoute>
              }
            />
            <Route path="/services/:id" element={<ServiceDetailPage />} />
            <Route path="/tasks" element={<TasksPage />} />
            <Route
              path="/tasks/new"
              element={
                <ProtectedRoute>
                  <NewTaskPage />
                </ProtectedRoute>
              }
            />
            <Route path="/tasks/:id" element={<TaskDetailPage />} />
            <Route
              path="/messages/:chatId?"
              element={
                <ProtectedRoute>
                  <MessagesPage />
                </ProtectedRoute>
              }
            />
            <Route path="/auth/login" element={<LoginPage />} />
            <Route path="/auth/register" element={<RegisterPage />} />
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <DashboardPage />
                </ProtectedRoute>
              }
            />
            <Route path="/orders/:orderId/dispute" element={<ProtectedRoute><DisputePage /></ProtectedRoute>} />
            <Route
              path="/moderation/activate"
              element={<ProtectedRoute><ModeratorActivationPage /></ProtectedRoute>}
            />
            <Route path="/moderation/disputes" element={<ProtectedRoute><DisputeQueuePage /></ProtectedRoute>} />
            <Route path="/favorites" element={<ProtectedRoute><FavoritesPage /></ProtectedRoute>} />
            <Route path="/availability" element={<ProtectedRoute><AvailabilityPage /></ProtectedRoute>} />
            <Route path="/users/:id" element={<UserProfilePage />} />
            <Route path="/companies/:id" element={<CompanyProfilePage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
