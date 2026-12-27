import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, ProtectedRoute } from "./auth/AuthContext";
import AppShell from "./components/AppShell";
import { ToastProvider } from "./ui";
import Browse from "./pages/Browse";
import Cart from "./pages/Cart";
import Checkout from "./pages/Checkout";
import Chat from "./pages/Chat";
import Connect from "./pages/Connect";
import Login from "./pages/Login";
import Onboarding from "./pages/Onboarding";
import Orders from "./pages/Orders";
import Profile from "./pages/Profile";
import Register from "./pages/Register";
import Restaurant from "./pages/Restaurant";
import GroupOrder from "./pages/GroupOrder";
import JoinGroup from "./pages/JoinGroup";
import PendingInviteRedirect from "./components/group/PendingInviteRedirect";

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <PendingInviteRedirect />
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/join/:code" element={<JoinGroup />} />
          <Route path="/welcome" element={<ProtectedRoute onboarding><Onboarding /></ProtectedRoute>} />
          <Route element={<ProtectedRoute><AppShell /></ProtectedRoute>}>
            <Route path="/" element={<Navigate to="/chat" replace />} />
            <Route path="/chat" element={<Chat />} />
            <Route path="/browse" element={<Browse />} />
            <Route path="/restaurants/:id" element={<Restaurant />} />
            <Route path="/orders" element={<Orders />} />
            <Route path="/cart" element={<Cart />} />
            <Route path="/checkout" element={<Checkout />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/connect" element={<Connect />} />
            <Route path="/group/:id" element={<GroupOrder />} />
          </Route>
        </Routes>
      </AuthProvider>
    </ToastProvider>
  );
}
