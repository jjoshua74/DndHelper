import { Routes, Route, NavLink } from "react-router-dom";
import UploadPage from "./pages/UploadPage";
import SessionsPage from "./pages/SessionsPage";
import RecordsPage from "./pages/RecordsPage";
import RecordDetailPage from "./pages/RecordDetailPage";
import "./App.css";

export default function App() {
  return (
    <div className="app">
      <nav className="sidebar">
        <h1 className="logo">D&amp;D Notes</h1>
        <NavLink to="/upload">Upload Session</NavLink>
        <NavLink to="/sessions">Sessions</NavLink>
        <NavLink to="/records">Records</NavLink>
      </nav>
      <main className="content">
        <Routes>
          <Route path="/" element={<RecordsPage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/sessions" element={<SessionsPage />} />
          <Route path="/records" element={<RecordsPage />} />
          <Route path="/records/:recordId" element={<RecordDetailPage />} />
        </Routes>
      </main>
    </div>
  );
}
