import { Link } from 'react-router-dom'
import Messages from '../components/Messages.jsx'
import Page from '../components/Page.jsx'
import { capital, shortDay } from '../format.js'
import useLoad from '../hooks/useLoad.js'
import { call } from '../odoo.js'
import './Enquiries.css'

const linkTo = ({ kind, id, day }) =>
  ({
    appointment: `/appointments?day=${day}&open=${id}`,
    stay: `/boarding?day=${day}&open=${id}`,
    bill: `/bills/${id}`,
  })[kind]

function Bookings() {
  const { data, error } = useLoad(() => call('crm.lead', 'enquiries'))
  const bookings = (data || [])
    .filter((enquiry) => enquiry.booking)
    .sort((a, b) => b.booking.day.localeCompare(a.booking.day))

  return (
    <Page title="Bookings" subtitle="Enquiries converted to bookings">
      <Messages error={error} isReady={Boolean(data)} />
      {data && (
        <section className="card">
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Owner</th>
                  <th scope="col">Pet</th>
                  <th scope="col">Booked</th>
                  <th scope="col">When</th>
                  <th scope="col">With</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {bookings.map(({ booking, ...enquiry }) => (
                  <tr key={enquiry.id}>
                    <td>
                      <Link to={`/booking-details/${enquiry.id}`}>{enquiry.contact_name}</Link>
                      <span className="owner-phone">{enquiry.phone}</span>
                    </td>
                    <td>
                      <span>{enquiry.pet_name}</span>
                      {enquiry.pet_breed && <span className="pet-breed">{enquiry.pet_breed}</span>}
                    </td>
                    <td>{enquiry.service}</td>
                    <td>
                      <Link to={linkTo(booking)}>
                        {shortDay(booking.day)}
                        {booking.time && `, ${booking.time}`}
                      </Link>
                    </td>
                    <td>{booking.with || ''}</td>
                    <td>
                      <span className="chip ok">{capital(booking.state)}</span>
                    </td>
                  </tr>
                ))}
                {bookings.length === 0 && (
                  <tr>
                    <td colSpan="6">No bookings yet.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </Page>
  )
}

export default Bookings
