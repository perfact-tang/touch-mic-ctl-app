// Use the public Firestore endpoint. Access is limited by firestore.rules.
const form = document.querySelector('.signup form')
const submit = form.querySelector('button')
const address = form.querySelector('#email')
const alertBox = form.querySelector('[role=alert]')
const database = 'projects/touch-mic-ctl-app/databases/(default)/documents'
const pattern = /^[a-z0-9_+%'-]+([.][a-z0-9_+%'-]+)*@[a-z0-9]([a-z0-9-]*[a-z0-9])?([.][a-z0-9]([a-z0-9-]*[a-z0-9])?)*[.][a-z]{2,63}$/
submit.disabled = false
form.addEventListener('submit', async event => {
  event.preventDefault()
  if (submit.disabled) return
  const email = address.value.trim().toLowerCase()
  if (!form.checkValidity() || !pattern.test(email)) {
    alertBox.textContent = form.dataset.invalid
    if (!form.reportValidity()) return
    address.focus()
    return
  }
  const label = submit.textContent
  submit.disabled = true
  submit.textContent = form.dataset.busy
  alertBox.textContent = ''
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 15000)
  try {
    const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('')
    const fields = {
      email: {stringValue: email},
      language: {stringValue: form.dataset.lang},
      status: {stringValue: 'pending'},
      consent: {booleanValue: true}
    }
    const response = await fetch('https://firestore.googleapis.com/v1/' + database + ':commit', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      signal: controller.signal, credentials: 'omit',
      body: JSON.stringify({writes:[{
        update: {name: database + '/wishlist/' + id, fields},
        currentDocument: {exists:false},
        updateTransforms: [{fieldPath:'createdAt', setToServerValue:'REQUEST_TIME'}]
      }]})
    })
    if (!response.ok || !(await response.json()).commitTime) throw Error('Not committed')
    form.reset()
    form.hidden = true
    const confirmation = document.querySelector('.signup section')
    confirmation.hidden = false
    confirmation.focus()
  } catch {
    alertBox.textContent = form.dataset.error
  } finally {
    clearTimeout(timer)
    submit.disabled = false
    submit.textContent = label
  }
})
