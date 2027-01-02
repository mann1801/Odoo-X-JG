import './Pager.css'

// Previous, page numbers and Next under a list. Hidden while everything fits on one page.
//
//   <Pager page={2} pages={5} total={48} size={10} onPage={setPage} />
function Pager({ page, pages, total, size, onPage, label = 'Pages' }) {
  if (pages <= 1) return null
  const first = Math.max(1, Math.min(page - 1, pages - 2))
  const near = [first, first + 1, first + 2].filter((number) => number <= pages)
  const numbers = [...new Set([1, ...near, pages])]

  return (
    <nav className="pager" aria-label={label}>
      <span className="muted">
        {(page - 1) * size + 1} to {Math.min(page * size, total)} of {total}
      </span>
      <div className="pager-buttons">
        <button type="button" disabled={page <= 1} onClick={() => onPage(page - 1)}>
          Previous
        </button>
        {numbers.map((number, index) => (
          <span key={number} className="pager-number">
            {index > 0 && number - numbers[index - 1] > 1 && <span aria-hidden="true">…</span>}
            <button
              type="button"
              aria-label={`Page ${number}`}
              aria-current={number === page ? 'page' : undefined}
              onClick={() => onPage(number)}
            >
              {number}
            </button>
          </span>
        ))}
        <button type="button" disabled={page >= pages} onClick={() => onPage(page + 1)}>
          Next
        </button>
      </div>
    </nav>
  )
}

export default Pager
