import { HashRouter, Navigate, Route, Routes } from 'react-router-dom'
import EnquiriesProvider from './context/EnquiriesProvider.jsx'
import Appointments from './pages/Appointments.jsx'
import Bill from './pages/Bill.jsx'
import Boarding from './pages/Boarding.jsx'
import BookingDetails from './pages/BookingDetails.jsx'
import Bookings from './pages/Bookings.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Enquiries from './pages/Enquiries.jsx'
import HealthCard from './pages/HealthCard.jsx'
import Login from './pages/Login.jsx'
import Pets from './pages/Pets.jsx'
import Styles from './pages/Styles.jsx'
import Visit from './pages/Visit.jsx'

// HashRouter (addresses like /#/boarding) works the same in development and inside Odoo.
function App() {
  return (
    <EnquiriesProvider>
      <HashRouter>
        <Routes>
          <Route path="/" element={<Enquiries />} />
          <Route path="/booking-details/:enquiryId" element={<BookingDetails />} />
          <Route path="/bookings" element={<Bookings />} />
          <Route path="/login" element={<Login />} />
        <Route path="/appointments" element={<Appointments />} />
          <Route path="/visit" element={<Visit />} />
          <Route path="/boarding" element={<Boarding />} />
          <Route path="/bills" element={<Bill />} />
          <Route path="/pets" element={<Pets />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/health-card" element={<HealthCard />} />
          <Route path="/styles" element={<Styles />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </HashRouter>
    </EnquiriesProvider>
  )
}

export default App
