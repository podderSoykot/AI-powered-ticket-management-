import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AdminLayout } from "./components/AdminLayout";
import { Layout } from "./components/Layout";
import { SupportChatWidget } from "./components/SupportChatWidget";
import { RequireAdmin } from "./components/RequireAdmin";
import { RequireAgent } from "./components/RequireAgent";
import { AuthProvider } from "./context/AuthContext";
import { AdminCommissionPayoutsPage } from "./pages/admin/AdminCommissionPayoutsPage";
import { AdminBookingsPage } from "./pages/admin/AdminBookingsPage";
import { AdminBusesPage } from "./pages/admin/AdminBusesPage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminRoutesPage } from "./pages/admin/AdminRoutesPage";
import { AdminTripsPage } from "./pages/admin/AdminTripsPage";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
import { BookingsPage } from "./pages/BookingsPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RegisterPage } from "./pages/RegisterPage";
import { TripPage } from "./pages/TripPage";
import { SupportAssistantPage } from "./pages/SupportAssistantPage";
import { AgentAccountPage } from "./pages/AgentAccountPage";
import { AgentDeskPage } from "./pages/AgentDeskPage";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/trips/:tripId" element={<TripPage />} />
            <Route path="/bookings" element={<BookingsPage />} />
            <Route path="/support-assistant" element={<SupportAssistantPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route element={<RequireAgent />}>
              <Route path="/agent/desk" element={<AgentDeskPage />} />
              <Route path="/agent/account" element={<AgentAccountPage />} />
            </Route>
            <Route element={<RequireAdmin />}>
              <Route path="admin" element={<AdminLayout />}>
                <Route index element={<AdminDashboardPage />} />
                <Route path="buses" element={<AdminBusesPage />} />
                <Route path="routes" element={<AdminRoutesPage />} />
                <Route path="trips" element={<AdminTripsPage />} />
                <Route path="bookings" element={<AdminBookingsPage />} />
                <Route path="commission-payouts" element={<AdminCommissionPayoutsPage />} />
                <Route path="users" element={<AdminUsersPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
        <SupportChatWidget />
      </AuthProvider>
    </BrowserRouter>
  );
}