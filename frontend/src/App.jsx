import { HashRouter, Navigate, Route, Routes } from 'react-router-dom'
import SessionProvider from './context/SessionProvider.jsx'
import useSession from './context/useSession.js'
import Appointments from './pages/Appointments.jsx'
import Bill from './pages/Bill.jsx'
import Bills from './pages/Bills.jsx'
import Boarding from './pages/Boarding.jsx'
import BookingDetails from './pages/BookingDetails.jsx'
import Bookings from './pages/Bookings.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Enquiries from './pages/Enquiries.jsx'
import HealthCard from './pages/HealthCard.jsx'
import NoRole from './pages/NoRole.jsx'
import ParentBook from './pages/ParentBook.jsx'
import ParentHome from './pages/ParentHome.jsx'
import Pets from './pages/Pets.jsx'
import Reminders from './pages/Reminders.jsx'
import Stock from './pages/Stock.jsx'
import Styles from './pages/Styles.jsx'
import Visit from './pages/Visit.jsx'
import { homeFor, screens } from './screens.js'

// Pet parents have their own screens. Odoo only gives them their own family's pets.
function ParentScreens() {
  return (
    <Routes>
      <Route path="/" element={<ParentHome />} />
      <Route path="/book" element={<ParentBook />} />
      <Route path="/health-card/:petId" element={<HealthCard />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function Screens() {
  const { user, can } = useSession()
  if (can('pet_parent')) return <ParentScreens />
  if (!user.roles.length) return <NoRole />

  const home = <Navigate to={homeFor(can)} replace />
  // Opens a screen only for the roles that have it in their menu
  const only = (menuItem, screen) =>
    can(...screens.find(({ to }) => to === menuItem).roles) ? screen : home

  return (
    <Routes>
      <Route path="/" element={only('/', <Enquiries />)} />
      <Route path="/booking-details/:enquiryId" element={only('/', <BookingDetails />)} />
      <Route path="/bookings" element={only('/bookings', <Bookings />)} />
      <Route path="/appointments" element={<Appointments />} />
      <Route path="/reminders" element={only('/reminders', <Reminders />)} />
      <Route path="/visit" element={only('/visit', <Visit />)} />
      <Route path="/visit/:appointmentId" element={only('/visit', <Visit />)} />
      <Route path="/boarding" element={<Boarding />} />
      <Route path="/bills" element={only('/bills', <Bills />)} />
      <Route path="/bills/:billId" element={only('/bills', <Bill />)} />
      <Route path="/pets" element={<Pets />} />
      <Route path="/pets/:petId" element={<Pets />} />
      <Route path="/health-card/:petId" element={<HealthCard />} />
      <Route path="/stock" element={only('/stock', <Stock />)} />
      <Route path="/dashboard" element={only('/dashboard', <Dashboard />)} />
      <Route path="/styles" element={<Styles />} />
      <Route path="*" element={home} />
    </Routes>
  )
}

// HashRouter (addresses like /#/boarding) works the same in development and inside Odoo.
function App() {
  return (
    <SessionProvider>
      <HashRouter>
        <Screens />
      </HashRouter>
    </SessionProvider>
  )
}

export default App
