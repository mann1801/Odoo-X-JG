import { useState } from 'react'

// Splits a short list that is already loaded into pages.
//
//   const { shown, pager } = usePages(rows, 10)
//   {shown.map(...)} <Pager {...pager} />
export default function usePages(rows = [], size = 10) {
  const [asked, setPage] = useState(1)
  const pages = Math.max(1, Math.ceil(rows.length / size))
  const page = Math.min(asked, pages) // the list can get shorter
  return {
    shown: rows.slice((page - 1) * size, page * size),
    pager: { page, pages, size, total: rows.length, onPage: setPage },
  }
}
