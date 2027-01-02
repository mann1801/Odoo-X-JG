import { useNavigate } from 'react-router-dom'
import useAction from '../hooks/useAction.js'
import { call } from '../odoo.js'

// Opens the bill of an appointment or a stay, and makes it the first time.
// <BillButton billId={stay.bill_id} boarding_ids={[stay.id]} />
function BillButton({ billId, className = 'btn-secondary', ...sources }) {
  const navigate = useNavigate()
  const { run, isBusy, error } = useAction()

  const open = () =>
    run(async () => {
      const id = billId || (await call('sale.order', 'create_bill', [], sources)).id
      navigate(`/bills/${id}`)
    })

  return (
    <>
      <button type="button" className={className} disabled={isBusy} onClick={open}>
        {billId ? 'Open bill' : 'Make bill'}
      </button>
      {error && (
        <div className="notice bad" role="alert">
          {error}
        </div>
      )}
    </>
  )
}

export default BillButton
