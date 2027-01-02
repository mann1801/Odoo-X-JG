// Files from the computer or phone, ready to send to Odoo as base64 text
const MAX_PHOTO_SIDE = 1280

export function readFile(file) {
  if (file.size > 10 * 1024 * 1024) return Promise.reject(new Error('This file is too big. The limit is 10 MB.'))
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result.split(',')[1] || '')
    reader.onerror = () => reject(new Error('This file could not be read. Try another one.'))
    reader.readAsDataURL(file)
  })
}

// Phone photos are very large. A smaller copy uploads fast, and doesn't carry the place where it was taken.
export async function readPhoto(file) {
  let photo
  try {
    photo = await createImageBitmap(file)
  } catch {
    throw new Error('This photo could not be opened. Choose a JPG or PNG photo.')
  }
  const scale = Math.min(1, MAX_PHOTO_SIDE / Math.max(photo.width, photo.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.max(1, Math.round(photo.width * scale))
  canvas.height = Math.max(1, Math.round(photo.height * scale))
  const context = canvas.getContext('2d')
  context.fillStyle = '#fff' // behind transparent photos
  context.fillRect(0, 0, canvas.width, canvas.height)
  context.drawImage(photo, 0, 0, canvas.width, canvas.height)
  photo.close()
  return canvas.toDataURL('image/jpeg', 0.85).split(',')[1]
}
