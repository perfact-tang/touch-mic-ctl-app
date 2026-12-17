const menu = document.querySelector('#toggle')
const nav = document.querySelector('#nav')
const language = document.querySelector('.language')

function showNav(open) {
  menu.setAttribute('aria-expanded', String(open))
  nav.classList.toggle('open', open)
}

menu?.addEventListener('click', () => {
  showNav(menu.getAttribute('aria-expanded') !== 'true')
})
document.addEventListener('click', event => {
  if (menu && !menu.contains(event.target)) showNav(false)
  if (!language.contains(event.target)) language.open = false
})
document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return
  if (language.open) {
    language.open = false
    language.querySelector('summary').focus()
  } else if (nav?.classList.contains('open')) {
    showNav(false)
    menu.focus()
  }
})
for (const link of language.querySelectorAll('[data-lang]')) {
  link.addEventListener('click', () => {
    try { localStorage.setItem('touchmic-language', link.dataset.lang) } catch {}
    link.hash = location.hash
    language.open = false
  })
}
