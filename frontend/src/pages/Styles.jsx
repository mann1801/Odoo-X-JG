import Page from '../components/Page.jsx'

// Every shared style in one place. Copy from here when you build a screen.
function Styles() {
  return (
    <Page
      title="Shared styles"
      subtitle="Copy these into your screen"
      actions={
        <>
          <button type="button" className="btn-secondary">
            Second choice
          </button>
          <button type="button" className="btn">
            Main action
          </button>
        </>
      }
    >
      <div className="columns">
        <section className="card wide">
          <h2>Table</h2>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Item</th>
                  <th scope="col">Status</th>
                  <th scope="col" className="number">
                    Amount
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <th scope="row">Vet consultation</th>
                  <td>
                    <span className="chip ok">Paid</span>
                  </td>
                  <td className="number">₹500</td>
                </tr>
                <tr>
                  <th scope="row">Full Grooming Session</th>
                  <td>
                    <span className="chip warn">Draft</span>
                  </td>
                  <td className="number">₹1,500</td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
        <section className="card">
          <h2>Form and messages</h2>
          <label className="field">
            Owner name
            <input type="text" />
          </label>
          <label className="field">
            Dog or cat
            <select>
              <option>Dog</option>
              <option>Cat</option>
            </select>
          </label>
          <div className="notice ok" role="status">
            <strong>Booked.</strong> Chiku with Dr. Asha at 10:20.
          </div>
          <div className="notice warn">Coco is anxious, so only the senior groomer can take this.</div>
          <div className="notice bad" role="alert">
            <strong>Can't book this time.</strong> Dr. Asha is already with Bruno at 10:00.
          </div>
        </section>
      </div>
    </Page>
  )
}

export default Styles
