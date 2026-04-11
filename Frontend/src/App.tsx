import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AdminLayout } from "./components/AdminLayout";
import { Layout } from "./components/Layout";
import { RequireAdmin } from "./components/RequireAdmin";
import { AuthProvider } from "./context/AuthContext";
import { AdminBookingsPage } from "./pages/admin/AdminBookingsPage";
import { AdminBusesPage } from "./pages/admin/AdminBusesPage";
import { AdminDashboardPage } from "./pages/admin/AdminDashboardPage";
import { AdminRoutesPage } from "./pages/admin/AdminRoutesPage";
import { AdminTripsPage } from "./pages/admin/AdminTripsPage";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
import { BookingsPage } from "./pages/BookingsPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { TripPage } from "./pages/TripPage";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/trips/:tripId" element={<TripPage />} />
            <Route path="/bookings" element={<BookingsPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route element={<RequireAdmin />}>
              <Route path="admin" element={<AdminLayout />}>
                <Route index element={<AdminDashboardPage />} />
                <Route path="buses" element={<AdminBusesPage />} />
                <Route path="routes" element={<AdminRoutesPage />} />
                <Route path="trips" element={<AdminTripsPage />} />
                <Route path="bookings" element={<AdminBookingsPage />} />
                <Route path="users" element={<AdminUsersPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}