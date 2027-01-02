import { Link } from 'react-router-dom'
import Page from '../components/Page.jsx'
import useEnquiries from '../context/useEnquiries.js'

function Bookings() {
  const { enquiries } = useEnquiries()
  const bookings = enquiries.filter((enquiry) => enquiry.status === 'Converted')

  return (
    <Page title="Bookings" subtitle="Enquiries converted to bookings">
      <section className="card">
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Owner</th>
                <th scope="col">Pet</th>
                <th scope="col">Wants</th>
                <th scope="col">Source</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {bookings.map((booking) => (
                <tr key={booking.id}>
                  <td>
                    <Link to={`/booking-details/${booking.id}`}>{booking.owner}</Link>
                    <span className="owner-phone">{booking.phone}</span>
                  </td>
                  <td>
                    <span>{booking.pet}</span>
                    {booking.breed && <span className="pet-breed">{booking.breed}</span>}
                  </td>
                  <td>{booking.wants}</td>
                  <td>{booking.source}</td>
                  <td>
                    <span className="chip ok">Booked</span>
                  </td>
                </tr>
              ))}
              {bookings.length === 0 && (
                <tr>
                  <td colSpan="5">No bookings yet.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </Page>
  )
}

export default Bookings
