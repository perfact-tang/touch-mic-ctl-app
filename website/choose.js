// Resolve only the neutral URL. A shared localized link always wins.
(() => {
  let lang
  try { lang = localStorage.getItem('touchmic-language') } catch {}
  const supported = ['en', 'ja', 'zh']
  if (!supported.includes(lang)) {
    const preferences = navigator.languages || [navigator.language]
    lang = preferences.map(tag => tag.split('-')[0]).find(code => supported.includes(code)) || 'en'
  }
  location.replace('/' + lang + location.pathname + location.search + location.hash)
})()
